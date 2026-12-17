"""G2 of the jackdaw 1.3.0 upgrade (notes/decisions/upstream/jackdaw_130/plan.md): compare the golden record of 0.2.3
with the one of 1.3.0, record by record, and explain each difference from the lossless dumps.

    python compare_golden.py OLD.jsonl NEW.jsonl OLD_LOSSLESS.jsonl.gz NEW_LOSSLESS.jsonl[.gz] > report.txt

Prints, per record group (nat v1, nat v2, nat v3, py ..., shop, vec, unseeded): how many records differ and which
fields; for observation keys that differ, which array positions differ (decoded from the lossless dumps), counted
over all differing records."""
from __future__ import annotations

import base64
import gzip
import json
import sys
from collections import Counter, defaultdict

import numpy as np


def read(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        return [json.loads(line) for line in f]


def group(tag: str) -> str:
    if "space" in tag:
        return "space"
    p = tag.split()
    return " ".join(p[:2]) if p[0] in ("nat", "py") else p[0]


def arr(v):
    dtype, shape, b64 = v
    return np.frombuffer(base64.b64decode(b64), dtype=np.dtype(dtype)).reshape(shape)


def main() -> None:
    old, new, lo, ln = (read(p) for p in sys.argv[1:5])
    assert len(old) == len(new) == len(lo) == len(ln), "record counts differ"
    rec_diff = Counter()
    rec_all = Counter()
    field_diff = defaultdict(Counter)
    pos_diff = defaultdict(Counter)          # (group, obs key) -> flat index -> count
    first = {}
    for i, (a, b) in enumerate(zip(old, new)):
        tag = a.get("tag") or a.get("space")
        assert tag == (b.get("tag") or b.get("space")), f"record {i}: tags differ {tag!r}"
        g = group(tag)
        rec_all[g] += 1
        if a == b:
            continue
        rec_diff[g] += 1
        first.setdefault(g, tag)
        for k in sorted(set(a) | set(b)):
            if a.get(k) == b.get(k):
                continue
            field_diff[g][k] += 1
            if k == "obs":
                oa, ob = lo[i]["obs"], ln[i]["obs"]
                for key in sorted(set(oa) | set(ob)):
                    if oa.get(key) == ob.get(key):
                        continue
                    field_diff[g][f"obs.{key}"] += 1
                    xa, xb = arr(oa[key]).ravel(), arr(ob[key]).ravel()
                    if xa.shape != xb.shape:
                        pos_diff[(g, key)]["shape"] += 1
                        continue
                    for j in np.flatnonzero(xa != xb):
                        pos_diff[(g, key)][int(j)] += 1
    for g in sorted(rec_all):
        print(f"{g}: {rec_diff[g]} of {rec_all[g]} records differ" + (f" (first: {first[g]})" if g in first else ""))
        for k, n in sorted(field_diff[g].items()):
            print(f"    {k}: {n}")
    print()
    for (g, key), c in sorted(pos_diff.items()):
        idx = sorted(c, key=lambda x: (isinstance(x, str), x))
        spans, cur = [], None
        for j in idx:
            if isinstance(j, str):
                spans.append(j)
            elif cur and j == cur[1] + 1:
                cur[1] = j
            else:
                cur = [j, j]
                spans.append(cur)
        txt = ", ".join(s if isinstance(s, str) else (f"{s[0]}" if s[0] == s[1] else f"{s[0]}-{s[1]}") for s in spans)
        print(f"{g} obs.{key}: positions {txt}")


if __name__ == "__main__":
    main()
