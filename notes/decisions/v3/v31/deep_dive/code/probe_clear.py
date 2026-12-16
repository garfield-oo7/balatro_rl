"""Check 6 follow-up: when a legal play clears the blind (menu >= 1), what does each final's greedy action do instead?

Classes: a clearing structural play (menu >= 1); a superset play (a non-structural play, menu 0, whose cards contain a
clearing structural combo: same score plus extra cards thrown away for free, if the extras do not score); another play;
a discard; anything else. Also the number of cards in the greedy play.

usage: python probe_clear.py [SEED]  -> data/clear_s<SEED>.json
"""
import json
import sys
from collections import Counter

import numpy as np
import torch as th

import common
from probe_choice import PLAY, DISCARD, logits_of, masked_logp


def main() -> None:
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    models = {"v31": common.load("v31", seed).policy, "v3": common.load("v3", seed).policy}
    res = {}
    for src in ("v31", "v3"):
        store, masks, names, tabs = common.load_states(f"states_{src}_s{seed}")
        ph = store["global"][:, :6].argmax(1)
        rows = []
        for r in np.flatnonzero((ph == 1) & (store["entity_counts"][:, 0] <= 8)):
            tab = tabs.get(int(r))
            legal = np.flatnonzero(masks[r])
            if tab is not None and any(a < len(tab) and tab[a][0] == PLAY and store["menu"][r, a] >= 1 for a in legal):
                rows.append(r)
        rows = np.array(rows)
        for kind, pol in models.items():
            c, ncards = Counter(), Counter()
            for s in range(0, len(rows), 256):
                rr = rows[s:s + 256]
                obs = common.tens(common.obs_for(kind, {k: v[rr] for k, v in store.items()}))
                with th.no_grad():
                    g = masked_logp(logits_of(pol, obs), th.as_tensor(masks[rr])).argmax(1)
                for j, r in enumerate(rr):
                    tab, a = tabs[int(r)], int(g[j])
                    t = tab[a] if a < len(tab) else (None,)
                    if t[0] == PLAY:
                        ncards[len(t[2])] += 1
                        if store["menu"][r, a] >= 1:
                            c["clearing_structural_play"] += 1
                        else:
                            mine = set(t[2])
                            sup = any(set(tab[b][2]) < mine for b in np.flatnonzero(masks[r])
                                      if b < len(tab) and tab[b][0] == PLAY and store["menu"][r, b] >= 1)
                            c["superset_of_clearing_play" if sup else "other_play"] += 1
                    elif t[0] == DISCARD:
                        c["discard"] += 1
                    else:
                        c["other"] += 1
            n = sum(c.values())
            res[f"{kind}_on_{src}_states"] = {"n": n, **{k: round(v / n, 4) for k, v in c.items()},
                                              "play_card_count": dict(sorted(ncards.items()))}
            print(kind, "on", src, res[f"{kind}_on_{src}_states"], flush=True)
    (common.DATA / f"clear_s{seed}.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
