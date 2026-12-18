"""For every differing `global` K line: does the 1.3.0 side hold any nonzero in [159:211]? Does the base side?"""
import gzip, sys
from collections import Counter
c = Counter()
for a, b in sys.argv[1::2], sys.argv[2::2]:
    pass
for fa, fb in [(sys.argv[1], sys.argv[2]), (sys.argv[3], sys.argv[4])]:
    for la, lb in zip(gzip.open(fa, "rt"), gzip.open(fb, "rt")):
        if la == lb or not la.startswith("K"):
            continue
        pa, pb = la.rstrip("\n").split("\t"), lb.rstrip("\n").split("\t")
        if pa[2] != "global":
            c["non_global_diff"] += 1
            continue
        def nz(s):
            r = s.partition(" ")[2]
            return {int(kv.split(":")[0]) for kv in r.split(",")} if r else set()
        ha = {i for i in nz(pa[3]) if 159 <= i < 211}
        hb = {i for i in nz(pb[3]) if 159 <= i < 211}
        c["diff_lines"] += 1
        c["try_hist_nonzero"] += bool(hb)
        c["base_hist_nonzero"] += bool(ha)
        c["outs_only_diff(base hist empty)"] += not ha
print(dict(c))
