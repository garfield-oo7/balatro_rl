"""Stage 2 seed check: no game seed in the Stage 2 test data is a panel (100000-100299) or pilot (200000-200029) seed,
and every seed is in an allowed range. Any Python; reads files only.

Collected from every *.jsonl.gz under DATADIR: each record's `seed` field and, for every snapshot in the record
(`snap`, every `off` variant, `nohist`), `rng.seed` and `run.seed`. Allowed: the Stage 2 block 751001-753999 (this
helper's brief), discard_fixture.py's random part 11-40, and the reused inputs: Stage 0 walks 700101-700143 and Stage 1
tapes 710001-710100. Exit status 1 on any violation.
Usage: check_seeds.py DATADIR"""
import collections
import gzip
import json
import os
import sys

FORBIDDEN = [(100000, 100299), (200000, 200029)]
ALLOWED = [(751001, 753999), (11, 40), (700101, 700143), (710001, 710100)]


def main(d):
    seen, bad, files = collections.Counter(), [], []
    for root, _, fs in os.walk(d):
        files += [os.path.join(root, f) for f in fs if f.endswith(".jsonl.gz")]

    def note(s, where):
        try:
            v = int(s)
        except (TypeError, ValueError):
            bad.append([where, s, "not an integer seed"])
            return
        seen[v] += 1
        if any(lo <= v <= hi for lo, hi in FORBIDDEN) or not any(lo <= v <= hi for lo, hi in ALLOWED):
            bad.append([where, v, "outside the allowed ranges"])

    snaps = 0
    for p in sorted(files):
        with gzip.open(p, "rt") as f:
            for i, ln in enumerate(f):
                r = json.loads(ln)
                w = f"{os.path.relpath(p, d)}:{i}"
                if "seed" in r:
                    note(r["seed"], w)
                for k, s in [("snap", r.get("snap")), ("nohist", r.get("nohist")), *(r.get("off") or {}).items()]:
                    if isinstance(s, dict):
                        note(s["rng"]["seed"], f"{w}:{k}:rng")
                        note(s["run"]["seed"], f"{w}:{k}:run")
                        snaps += 1
    print(f"files {len(files)} snapshots {snaps} distinct seeds {len(seen)} range {min(seen, default=None)}-"
          f"{max(seen, default=None)} violations {len(bad)}")
    for b in bad[:10]:
        print("  BAD", b)
    return 1 if bad or not files else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
