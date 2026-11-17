"""Stage 2 steps 11-13 seed check (any Python, reads files only): no panel (100000-100299) or pilot (200000-200029) game
seed in the step 11 tapes and walks, the step 12 game records or the step 13 speed rows; every seed inside the
helper's block 760001-769999. Collects each record's `seed`, the trailing digits of every snapshot's `rng.seed` and
`run.seed` (the env prefixes T2 / C2 / BENCH are stripped) and, for speed rows, every reset seed 762001..last_seed.
Usage: check_seeds_1113.py FILE... [--control]   (--control plants seed 100005 and must exit 1)"""
import gzip
import json
import re
import sys

DIG = re.compile(r"(\d+)$")


def forbidden(s: int) -> bool:
    return 100000 <= s <= 100299 or 200000 <= s <= 200029


def seeds(rec):
    out = set()
    if isinstance(rec.get("seed"), int):
        out.add(rec["seed"])
    s = rec.get("snap")
    if isinstance(s, dict) and "rng" in s:
        for v in (s["rng"].get("seed"), (s.get("run") or {}).get("seed")):
            m = DIG.search(str(v or ""))
            if m:
                out.add(int(m.group(1)))
    if "last_seed" in rec:
        out |= set(range(762001, int(rec["last_seed"]) + 1))
    return out


def main():
    files = [a for a in sys.argv[1:] if not a.startswith("--")]
    control = "--control" in sys.argv
    allseen, bad, outside, n = set(), [], [], 0
    for p in files:
        op = gzip.open if p.endswith(".gz") else open
        with op(p, "rt") as f:
            for ln in f:
                if not ln.startswith("{"):
                    continue
                rec = json.loads(ln)
                n += 1
                s = seeds(rec)
                if control and n == 1:
                    s.add(100005)
                allseen |= s
                bad += [(p, x) for x in s if forbidden(x)]
                outside += [(p, x) for x in s if not 760001 <= x <= 769999]
    print(json.dumps({"files": len(files), "records": n, "distinct_seeds": len(allseen),
                      "min": min(allseen) if allseen else None, "max": max(allseen) if allseen else None,
                      "violations": len(bad), "outside_block": len(outside), "examples": (bad + outside)[:3]}))
    sys.exit(1 if bad or outside else 0)


if __name__ == "__main__":
    main()
