"""Stage 2 steps 9-10 seed check (any Python, reads files only): no panel (100000-100299) or pilot (200000-200029) game
seed in the step 9 records or the step 10 re-exported case files. Collects every record's `seed`, the searched seeds
(`seeds_tried`) and `rng.seed` / `run.seed` of every snapshot (`snap`, `pre`, `pre_off_B`, `after[*]`).
Usage: check_seeds_910.py FILE.jsonl.gz... [--control]   (--control plants seed 100005 and must exit 1)"""
import gzip
import json
import sys


def forbidden(s: int) -> bool:
    return 100000 <= s <= 100299 or 200000 <= s <= 200029


def seeds(rec):
    out = set()
    if isinstance(rec.get("seed"), (int, str)) and str(rec["seed"]).isdigit():
        out.add(int(rec["seed"]))
    out |= {int(x[0]) for x in rec.get("seeds_tried", [])}
    snaps = [rec.get("snap"), rec.get("pre"), rec.get("pre_off_B"), *(rec.get("after") or [])]
    for s in snaps:
        if isinstance(s, dict) and "rng" in s:
            for v in (s["rng"].get("seed"), s.get("run", {}).get("seed")):
                if v is not None and str(v).isdigit():
                    out.add(int(v))
    return out


def main():
    files = [a for a in sys.argv[1:] if not a.startswith("--")]
    control = "--control" in sys.argv
    allseen, bad, n = set(), [], 0
    for p in files:
        with gzip.open(p, "rt") as f:
            for ln in f:
                rec = json.loads(ln)
                n += 1
                s = seeds(rec)
                if control and n == 1:
                    s.add(100005)
                allseen |= s
                bad += [(p, rec.get("id"), x) for x in s if forbidden(x)]
    print(json.dumps({"files": len(files), "records": n, "distinct_seeds": len(allseen), "min": min(allseen),
                      "max": max(allseen), "violations": len(bad), "examples": bad[:3]}))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
