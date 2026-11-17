"""Control for 2.2 (py-42404f6, reads files only): the regenerated fixture part (discard_py.py, 640 table, seeds 11-40,
fixture_pick states) against the committed tests/fixtures/discard_menu.pkl random part of the frozen checkout: per
state the two arrays and every rng draw (seed and choice bytes), as discard_fixture.py check compares them.
Usage: discard_fixture_check.py DISCARD_DIR"""
import glob
import gzip
import json
import os
import pickle
import sys

import numpy as np

FROZEN = os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port")
fx = pickle.load(open(os.path.join(FROZEN, "tests", "fixtures", "discard_menu.pkl"), "rb"))
rand = [s for s in fx["states"] if s["tag"].startswith("random")]
mine = {}
for f in sorted(glob.glob(os.path.join(sys.argv[1], "a640_s*.jsonl.gz"))):
    for ln in gzip.open(f, "rt"):
        r = json.loads(ln)
        if r["fixture_pick"]:
            mine[f"random s{r['seed']} step{r['step']}"] = r
ok = 0
for s in rand:
    r = mine.get(s["tag"])
    if r is None:
        print("missing", s["tag"])
        continue
    p = np.asarray(r["obs"]["menu_discard"], dtype=np.float32).tobytes()
    q = np.asarray(r["obs"]["menu_discard_ratio"], dtype=np.float32).tobytes()
    draws = [("seed", e[1]) if e[0] == "rng_seed" else ("idx", np.asarray(e[1], dtype=np.int64).tobytes())
             for e in r["menu_log"] if e[0] in ("rng_seed", "choice")]
    same = p == s["p"] and q == s["r"] and draws == s["draws"]
    ok += same
    if not same:
        print("differ", s["tag"])
print(f"fixture {fx['commit'][:7]}: random-part states {len(rand)}, regenerated picks {len(mine)}, bit-equal {ok}")
sys.exit(0 if ok == len(rand) == len(mine) else 1)
