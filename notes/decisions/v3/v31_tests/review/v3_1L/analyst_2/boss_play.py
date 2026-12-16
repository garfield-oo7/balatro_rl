"""Discards used before the single hand on The Needle (and on The Serpent, The Eye, The Mouth, The Wall), in the 600
curve games at 5M of L, A2 and v3.1; per copy and pooled. Read-only. Usage: boss_play.py
Field: blinds rows `discards_used`, `outcome`, `discards_left`; a Fisher exact test on the loss rate L vs A2."""
import json
from collections import defaultdict
import numpy as np
from math import comb


def fisher_exact(t):
    """Two-sided Fisher exact test on a 2x2 table (no scipy in this setup): sum of tables at most as likely."""
    (a, b), (c, d) = t
    r1, c1, n = a + b, a + c, a + b + c + d
    pr = lambda x: comb(c1, x) * comb(n - c1, r1 - x) / comb(n, r1)
    p0 = pr(a)
    return None, sum(pr(x) for x in range(max(0, r1 + c1 - n), min(r1, c1) + 1) if pr(x) <= p0 * (1 + 1e-9))

JOBS = "/Users/garfield007/personal_projects/balatro_rl/jobs"
CURVES = {"L": f"{JOBS}/v31t/run/eval/v3_1L_5M_dev200", "A2": f"{JOBS}/v3a2/run/eval/curves/v3_0_short_5013504_dev200",
          "v31": f"{JOBS}/v31/run/eval/curves/v3_1_5013504_dev200"}
BOSSES = ["bl_needle", "bl_serpent", "bl_eye", "bl_mouth", "bl_wall"]
stats = defaultdict(dict)
for n, p in CURVES.items():
    d = json.load(open(f"{p}/results.json"))
    for b in BOSSES:
        allr = []
        for r in d["results"]:
            rows = [x for x in r["blinds"] if x["blind_key"] == b]
            allr += rows
            if b == "bl_needle":
                du = [x["discards_used"] for x in rows]
                lost = [x for x in rows if x["outcome"] != "beaten"]
                print(f"  {n:4} {r['agent']:16} Needle n={len(rows):3} discards used mean {np.mean(du):.2f}; lost {len(lost)}, "
                      f"of which died with discards left {sum(x['discards_left'] > 0 for x in lost)}")
        du = [x["discards_used"] for x in allr]
        lost = sum(x["outcome"] != "beaten" for x in allr)
        stats[b][n] = (len(allr), lost)
        print(f"{n:4} {b:11} n={len(allr):3} discards used mean {np.mean(du):.2f}  lost {lost} ({lost/len(allr):.2f})")
for b in BOSSES:
    (nl, ll), (na, la) = stats[b]["L"], stats[b]["A2"]
    print(f"Fisher L vs A2 {b}: L {ll}/{nl} vs A2 {la}/{na}, p={fisher_exact([[ll, nl-ll], [la, na-la]])[1]:.3f}")
