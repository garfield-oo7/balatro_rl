"""Restoration check on every saved exit: the network chose NextRound greedily there, so the restored observation's
masked argmax should be NextRound. Also with the record left out (sensitivity), and the record's blind-row check.
Usage: taskset -c 0,1 ~/.cache/jdvenvs/py-rust023/bin/python validate.py > validate.out"""
import glob, gzip, json, sys
from collections import Counter
import numpy as np
sys.path.insert(0, '.')
import buy_probability as bp
from sb3_contrib import MaskablePPO

st = bp.Stack()
tot = Counter()
for c, rp in bp.REPLAYS.items():
    model = MaskablePPO.load(bp.M13.format(c), device="cpu")
    games = {}
    for f in glob.glob(f"{bp.R24}/{rp}/ckpt/*.jsonl.gz"):
        for line in gzip.open(f, "rt"):
            g = json.loads(line); games[int(g["row"]["seed"])] = g["blinds"]
    s = Counter()
    for f in sorted(glob.glob(f"{bp.R24}/{rp}/exits/*.json.gz")):
        for x in json.load(gzip.open(f, "rt"))["exits"]:
            rec, chk = bp.last_round_record(x["snapshot"], games[int(x["deal"])], int(x["blinds_done"]))
            s["exits"] += 1; s["record_mismatch"] += chk != "ok"
            for tag, r in (("rec", rec), ("norec", None)):
                obs = st.inject(x["snapshot"], r); m, t = st.mask(), st.table()
                p, _ = bp.dist(model, obs, m)
                ty = [int(fa.action_type) for fa in t]
                pn = sum(p[i] for i, k in enumerate(ty) if k == bp.NEXT_ROUND)
                a = ty[int(np.argmax(p))]
                s[f"{tag} argmax NextRound"] += a == bp.NEXT_ROUND
                s[f"{tag} argmax {a}"] += 0
                if a != bp.NEXT_ROUND: s[f"{tag} argmax other type {a}"] += 1
                if pn < 0.6:
                    s[f"{tag} thin (P(next)<0.6)"] += 1; s[f"{tag} thin argmax NextRound"] += a == bp.NEXT_ROUND
                s[f"{tag} sum P(next)"] += pn
    print(f"copy {c}:", {k: (round(v, 1) if isinstance(v, float) else v) for k, v in sorted(s.items()) if v}, flush=True)
    tot.update(s)
print("pooled:", {k: (round(v, 1) if isinstance(v, float) else v) for k, v in sorted(tot.items()) if v})
