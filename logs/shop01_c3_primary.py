"""shop01 stage 1, the frozen C3 rule (notes/decisions/c3_preregistration.md): ft01_sK@1M + C3 minus ft01_sK@1M + C, paired
per panel seed, from data/jackdaw_42404f6/per_seed.csv; wins listed by seed.
Usage: .balatro/bin/python logs/shop01_c3_primary.py [K ...]   (default 1)"""
import collections
import csv
import math
import sys

import numpy as np

EVER_WON = (100079, 100230, 100276, 100279, 100093, 100292, 100257, 100095, 100091, 100108)
r = collections.defaultdict(dict)
for row in csv.DictReader(open("data/jackdaw_42404f6/per_seed.csv")):
    if row["mode"] in ("greedy", "n/a"):
        r[row["agent"]][int(row["seed"])] = float(row["blinds"])
ks = [int(k) for k in sys.argv[1:]] or [1]


def ci(x):
    return x.mean(), 1.96 * x.std(ddof=1) / math.sqrt(len(x))


diffs = []
for k in ks:
    a, b = f"ft01_s{k}@1M+shopC3", f"ft01_s{k}@1M+shopC"
    if a not in r or b not in r:
        sys.exit(f"missing rows: {a if a not in r else b}")
    seeds = sorted(r[b])
    assert sorted(r[a]) == seeds and len(seeds) == 300, "rows must cover the same 300 panel seeds"
    x, y = np.array([r[a][s] for s in seeds]), np.array([r[b][s] for s in seeds])
    d = x - y
    diffs.append(d)
    m, h = ci(d)
    verdict = "C3 BETTER" if (m >= 0.5 and m - h > 0) else "C3 WORSE" if m + h < 0 else "NO MEASURED DIFFERENCE"
    won_c3 = {s for s in seeds if r[a][s] >= 24}
    won_c = {s for s in seeds if r[b][s] >= 24}
    new, lost = sorted(won_c3 - won_c), sorted(won_c - won_c3)
    print(f"seed {k}: C3 {x.mean():.2f} vs C {y.mean():.2f}; d {m:+.2f} +/- {h:.2f} (CI {m - h:+.2f} to {m + h:+.2f}); "
          f"better {int((d > 0).sum())} / worse {int((d < 0).sum())} / same {int((d == 0).sum())} -> {verdict}")
    print(f"   wins: C3 {sorted(won_c3)}; C {sorted(won_c)}; new {new}; lost {lost}; "
          f"wins bar (>= 5 new, none lost): {'MET' if len(new) >= 5 and not lost else 'not met'}; "
          f"sign-test p for new-vs-lost {0.5 ** (len(new) + len(lost)) * sum(math.comb(len(new) + len(lost), i) for i in range(len(new), len(new) + len(lost) + 1)):.3f}")
    print(f"   ever-won seeds by C3: {[s for s in EVER_WON if s in won_c3]}")
if len(diffs) == 3:
    m, h = ci(np.mean(diffs[1:], 0))
    print(f"seeds 2-3 mean (decision, owner 1 Nov): {m:+.2f} +/- {h:.2f} (CI {m - h:+.2f} to {m + h:+.2f}) -> teacher {'C3' if m - h > 0 else 'C'}")
    m, h = ci(np.mean(diffs, 0))
    print(f"copies-mean over three seeds (reported beside it): {m:+.2f} +/- {h:.2f} (CI {m - h:+.2f} to {m + h:+.2f})")
