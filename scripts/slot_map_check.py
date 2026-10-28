"""slot01 pre-registration, "Monitoring": replay recorded teacher games and check the per-slot head's map at every hand
decision. A game is replayed in a fresh recording env (record_teacher.make_teacher_env, shop C in the shop phases)
with its recorded actions; every recorded observation must come back bit for bit (else the replay is not the recorded
game and the game is reported, not checked). At each hand decision:
- head on (slot_head.slot_layout): its play and discard slots must be the table's PlayHand and Discard entries in order,
  and each visible card row's rank must be the engine's card in that position;
- head off: counted, split into hand-size setting above 8 and other reasons.
Counts by cards in hand, decisions with no Discard block, and head-on mismatches (expected 0 except a hand of 9+ with a
setting of 8, e.g. DNA's copied card) go to stdout and --out as JSON.

Usage:
    .balatro/bin/python scripts/slot_map_check.py --data runs/teacher01_data runs/teacher01_data2 --workers 2 --out data/slot01/slot_map_check.json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))


def check_game(path: str) -> dict:
    import torch as th

    import scripted_shop as ss
    from record_teacher import make_teacher_env
    from slot_head import G_DISCARDS, G_HAND_SIZE, slot_layout
    th.set_num_threads(1)
    z = np.load(path)
    seed = int(Path(path).stem.split("_")[1])
    keys = [k[4:] for k in z.files if k.startswith("obs_")]
    env, ctrl = make_teacher_env(), ss.ShopController("C")
    obs, _ = env.reset(seed=seed)
    ctrl.start(seed)
    c: Counter = Counter()
    i, done = 0, False
    while not done:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        mask, table = env.action_masks(), env.action_table
        decision = ctrl.act(raw, phase, mask, table)
        if decision is None:
            if i >= len(z["label"]) or not all(np.array_equal(obs[k], z["obs_" + k][i]) for k in keys):
                return {"game": path, "replay_ok": False, "at": i}
            if phase == "selecting_hand":
                c["hand"] += 1
                kind, sel, on = slot_layout({k: th.as_tensor(obs[k][None]) for k in ("global", "entity_counts")})
                h = len(raw["hand"])
                if not bool(on[0]):
                    c["off_over_8" if round(float(obs["global"][G_HAND_SIZE]) * 15) > 8 else "off_other"] += 1
                    c[f"off_hand_{h}"] += 1
                else:
                    c["on"] += 1
                    c[f"on_hand_{h}"] += 1
                    c["on_no_discard"] += int(obs["global"][G_DISCARDS] == 0)
                    want = [(fa.action_type + 1, tuple(fa.card_target)) for fa in table if fa.action_type in (0, 1)]
                    got = [(int(kind[0, j]), tuple(np.flatnonzero(sel[0, j].numpy()).tolist())) for j in range(kind.shape[1]) if kind[0, j] > 0]
                    if got != want:
                        c["on_mismatch"] += 1
                        c[f"on_mismatch_hand_{h}"] += 1
                    ranks = [round(float(obs["hand_card"][j, 0]) * 14) for j in range(min(h, 8)) if obs["hand_card"][j, 7] < 0.5]
                    if ranks != [card.base.id for card in raw["hand"][:8] if card.facing != "back"]:
                        c["on_card_row_mismatch"] += 1
            a = int(z["acted"][i])
            i += 1
        else:
            a = decision[0]
        fa = table[a] if a < len(table) else None
        if fa is not None:
            ctrl.record_action(raw, phase, fa, decision[1] if decision is not None else "")
        obs, _, term, trunc, _ = env.step(a)
        done = term or trunc
    return {"game": path, "replay_ok": i == len(z["label"]), "counts": dict(c)}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data", nargs="+", required=True)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--out")
    args = p.parse_args()
    files = [str(f) for d in args.data for f in sorted(Path(d).glob("game_*.npz")) if not f.name.endswith(".tmp.npz")]
    total: Counter = Counter()
    bad = []
    with ProcessPoolExecutor(args.workers) as ex:
        for n, r in enumerate(ex.map(check_game, files, chunksize=4), 1):
            if not r["replay_ok"]:
                bad.append(r)
            else:
                total.update(r["counts"])
            if n % 50 == 0:
                print(f"{n}/{len(files)} games", flush=True)
    res = {"data": args.data, "games": len(files), "replay_failed": bad, "counts": dict(sorted(total.items()))}
    print(json.dumps(res, indent=1))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
