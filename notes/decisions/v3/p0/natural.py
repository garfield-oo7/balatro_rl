"""P0 natural states: (a) the natural Mega Arcana pack of seeds 789001-789399 (Charm Tag on the Small blind, skip, the
pack opens on an 8-card hand, no jokers or consumables held); (b) uniform-random play over the legal table
(A=4096, so the table is never subsampled), seeds 789001-789399, recording the table length in every state.

Usage: nice python notes/decisions/v3/p0/natural.py > notes/decisions/v3/p0/natural_out.txt"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from probe import env, snap, to_pack  # noqa: E402

ROWS_CAP, A = 192, 640


def charm_sample(e):
    lens, keys = [], Counter()
    for seed in range(789001, 789400):
        to_pack(e, "tag_charm", seed)
        s = snap(e)
        lens.append(len(e.table_tuples()))
        keys.update(c["center"] for c in s["areas"]["pack_cards"])
    lens = np.array(lens)
    print(json.dumps(dict(part="natural Mega Arcana (Charm), hand 8, nothing held", n=len(lens), max=int(lens.max()),
                          p50=float(np.median(lens)), p90=float(np.percentile(lens, 90)),
                          p99=float(np.percentile(lens, 99)), over_192=int((lens > ROWS_CAP).sum()),
                          over_640=int((lens > A).sum()))))
    print("pack card counts:", dict(keys.most_common()))


def random_play(e, seeds=range(789001, 789400), max_steps=600):
    rng = np.random.default_rng(0)
    by_phase = defaultdict(list)
    worst = {}
    shop_hand = []
    for seed in seeds:
        e.reset(seed=seed)
        for _ in range(max_steps):
            n = e.native
            tt = e.table_tuples()
            ph = n.phase
            by_phase[ph].append(len(tt))
            if ph == "shop":
                shop_hand.append(len(snap(e)["areas"]["hand"]))
            if len(tt) > worst.get(ph, (0,))[0]:
                s = snap(e)
                worst[ph] = (len(tt), seed, len(s["areas"]["hand"]), [c["center"] for c in s["areas"]["consumables"]],
                             [c["center"] for c in s["areas"]["pack_cards"]], len(s["areas"]["jokers"]))
            if not tt:
                break
            m = e.action_masks()
            legal = np.flatnonzero(m[:len(tt)])
            _, _, term, trunc, _ = e.step(int(rng.choice(legal)))
            if term or trunc:
                break
    for ph, v in sorted(by_phase.items()):
        v = np.array(v)
        print(json.dumps(dict(part="random play", phase=ph, states=len(v), max=int(v.max()), p99=float(np.percentile(v, 99)),
                              over_192=int((v > ROWS_CAP).sum()), over_640=int((v > A).sum()),
                              worst=worst[ph])))
    print(json.dumps(dict(part="random play", shop_states=len(shop_hand), max_hand_cards_in_shop=max(shop_hand))))


if __name__ == "__main__":
    e = env(4096)
    charm_sample(e)
    random_play(e)
