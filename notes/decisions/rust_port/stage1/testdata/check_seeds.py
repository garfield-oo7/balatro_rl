"""Stage 1 step 1 seed check: no game seed in the test data is a panel (100000-100299) or pilot (200000-200029) seed.

Reads every tape, case and fixture file under the data dir; collects the record seed fields and the game seed inside
every snapshot (snap.rng.seed and snap.run.seed); new data must be 710001 upwards, the Stage 0 inputs 700101-700143.
Exit status 1 on any violation. Usage: check_seeds.py DATADIR"""
import gzip, json, os, sys, collections

FORBIDDEN = [(100000, 100299), (200000, 200029)]
ALLOWED = [(710001, 10 ** 9), (700101, 700143)]
d = sys.argv[1]; seen = collections.Counter(); bad = []


def note(s, where):
    try:
        v = int(s)
    except (TypeError, ValueError):
        bad.append([where, s, "not an integer seed"]); return
    seen[v] += 1
    if any(lo <= v <= hi for lo, hi in FORBIDDEN) or not any(lo <= v <= hi for lo, hi in ALLOWED):
        bad.append([where, v, "outside the allowed ranges"])


def snap_seeds(snap, where):
    note(snap["rng"]["seed"], where + ":rng"); note(snap["run"]["seed"], where + ":run")


files = []
for root, _, fs in os.walk(d):
    files += [os.path.join(root, f) for f in fs if f.endswith(".jsonl.gz")]
for p in sorted(files):
    with gzip.open(p, "rt") as f:
        for i, l in enumerate(f):
            r = json.loads(l); w = f"{os.path.relpath(p, d)}:{i}"
            for k in ("seed",):
                if k in r: note(r[k], w)
            if isinstance(r.get("base"), dict): note(r["base"]["seed"], w + ":base")
            if "snap" in r: snap_seeds(r["snap"], w)
print("files", len(files), "distinct seeds", len(seen), "range", min(seen), max(seen), "violations", len(bad))
for b in bad[:10]: print("  BAD", b)
sys.exit(1 if bad else 0)
