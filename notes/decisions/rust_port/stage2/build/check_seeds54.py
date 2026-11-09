"""Seed check for this build's data (export54_py.py output): every record's `seed` and every snapshot's (`snap`, `pre`)
`rng.seed` and `run.seed` lies in the block 755001-756999 and is no panel (100000-100299) or pilot (200000-200029)
seed. Reuses check_seeds.py's rule with this block as the only allowed range. Exit status 1 on any violation; a
planted panel seed is the negative control (`--control`). Usage: check_seeds54.py DATADIR [--control]"""
import gzip
import json
import sys
from pathlib import Path

FORBIDDEN = [(100000, 100299), (200000, 200029)]
ALLOWED = [(755001, 756999)]


def seeds(rec):
    yield "record", rec["seed"]
    for k in ("snap", "pre"):
        s = rec.get(k)
        if isinstance(s, dict):
            yield f"{k}.rng", s["rng"]["seed"]
            yield f"{k}.run", s["run"]["seed"]


def main(d, control=False):
    bad, n = [], 0
    for p in sorted(Path(d).glob("*.jsonl.gz")):
        for i, ln in enumerate(gzip.open(p, "rt")):
            rec = json.loads(ln)
            if control and i == 0:
                rec["snap"]["rng"]["seed"] = "100005"
            for where, v in seeds(rec):
                n += 1
                v = int(v)
                if any(a <= v <= b for a, b in FORBIDDEN) or not any(a <= v <= b for a, b in ALLOWED):
                    bad.append((p.name, i, where, v))
    print(f"seeds checked {n}, violations {len(bad)}", bad[:5])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], "--control" in sys.argv))
