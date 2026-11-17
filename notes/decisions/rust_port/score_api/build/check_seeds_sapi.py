"""Seed check for this thread's data files (score API). Every integer under a key named "seed" or "seeds" (any depth,
JSON or JSON lines, gzip allowed) must be in this thread's block 780001-789999, or in a reused Stage 2 input range
named with --reuse LO-HI (the oracle replays Stage 2's own games, e.g. C's 761001-761300). Always refused: the panel
100000-100299, the pilot 200000-200029 and Stage 3's block 790001-799999.
--control plants a panel seed and must exit 1. Usage: check_seeds_sapi.py [--reuse LO-HI]... FILE... | --control"""
import gzip
import json
import sys

BLOCK = (780001, 789999)
REFUSED = [(100000, 100299), (200000, 200029), (790001, 799999)]


def seeds(x, key=None):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from seeds(v, k)
    elif isinstance(x, list):
        for v in x:
            yield from seeds(v, key)
    elif key in ("seed", "seeds") and isinstance(x, int) and not isinstance(x, bool):
        yield x


def records(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        text = f.read()
    try:
        yield json.loads(text)
    except json.JSONDecodeError:
        for ln in text.splitlines():
            if ln.strip().startswith("{"):
                yield json.loads(ln)


def check(paths, reuse):
    bad, n = [], 0
    for p in paths:
        for r in records(p):
            for s in seeds(r):
                n += 1
                if any(lo <= s <= hi for lo, hi in REFUSED) or not (
                        BLOCK[0] <= s <= BLOCK[1] or any(lo <= s <= hi for lo, hi in reuse)):
                    bad.append((p, s))
    return n, bad


args, reuse = sys.argv[1:], []
if args == ["--control"]:
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        f.write(json.dumps({"seed": 780001}) + "\n" + json.dumps({"x": {"seeds": [780002, 100150]}}) + "\n")
    n, bad = check([f.name], [])
    print(f"control: {n} seeds, planted panel seed -> {'refused' if bad else 'ACCEPTED'}")
    sys.exit(1 if bad else 0)
while args and args[0] == "--reuse":
    lo, hi = map(int, args[1].split("-"))
    reuse.append((lo, hi))
    args = args[2:]
n, bad = check(args, reuse)
print(json.dumps({"files": len(args), "seeds": n, "violations": len(bad), "examples": bad[:5]}))
sys.exit(1 if bad else 0)
