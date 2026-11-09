"""Cross-machine check of step 2.1 files: equal content apart from the wall-clock fields (`seconds` on decision and
end records, `valuation_seconds` / `decision_seconds` in play_seed's visit rows). Usage: xcheck.py DIR_A DIR_B TAG..."""
import gzip, json, sys
from pathlib import Path
CLOCK = {"seconds", "valuation_seconds", "decision_seconds"}


def strip(v):
    if isinstance(v, dict):
        return {k: strip(x) for k, x in v.items() if k not in CLOCK}
    if isinstance(v, list):
        return [strip(x) for x in v]
    return v


a, b, tags = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
n = bad = 0
for t in tags:
    for f in sorted((a / t).glob("s*.jsonl.gz")):
        ra = [strip(json.loads(l)) for l in gzip.open(f, "rt")]
        rb = [strip(json.loads(l)) for l in gzip.open(b / t / f.name, "rt")]
        ok = ra == rb
        n += 1
        bad += not ok
        print(t, f.name, len(ra), "records", "EQUAL" if ok else "DIFF")
print(f"{n - bad}/{n} files equal (wall-clock fields stripped)")
