"""Stage 3 steps 4-7 (builder A): the manifest of the data added after MANIFEST.json (which is not rewritten): counts,
the seed check and sha256 per file, for
- stage3_seqdeep/<C2|C2s|D2|E2>/s<seed>.jsonl.gz (seq_deep_py.py: 2.1's stage-2 games again, per-hand records),
- stage3_fixtures/seqfix/s<seed>.jsonl.gz (seq_fixtures_py.py: the step 5 fixtures and the O7 pair, seeds 794301+),
- stage3_fixtures/c3fix/*.jsonl.gz when present (step 7 fixtures).
Every record seed and every snapshot's `run.seed` / `rng.seed` must lie in 790001-799999 and outside the panel
(100000-100299) and pilot (200000-200029) blocks. Usage: manifest_a.py OUT.json [ROOT] [--control]"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manifest import lines, seed_ok, sha  # noqa: E402

SETS = ("stage3_seqdeep/*/s*.jsonl.gz", "stage3_fixtures/seqfix/s*.jsonl.gz", "stage3_fixtures/c3fix/*.jsonl.gz")


def main():
    import json
    out = Path(sys.argv[1])
    root = Path(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else Path("/tmp/jru")
    control = "--control" in sys.argv
    files, bad, counts = {}, [], Counter()
    for pat in SETS:
        for p in sorted(root.glob(pat)):
            rel = str(p.relative_to(root))
            files[rel] = sha(p)
            key = rel.split("/")[0] + "/" + rel.split("/")[1]
            for r in lines(p):
                counts[f"{key} {r['kind']}"] += 1
                seeds = [r.get("seed")] + ([r["snap"]["run"]["seed"], r["snap"]["rng"]["seed"]] if "snap" in r else [])
                if control and counts[f"{key} {r['kind']}"] == 1:
                    seeds.append(100001)
                for s in seeds:
                    if s is not None and not seed_ok(s):
                        bad.append((rel, r["kind"], s))
                if r["kind"] in ("decision", "fixture"):
                    for s in r.get("seq") or []:
                        counts[f"{key} seq records"] += 1
                        counts[f"{key} deep plays"] += "winner" in s
    res = {"block": [790001, 799999], "counts": dict(counts), "n_bad_seeds": len(bad), "bad_seeds": bad[:20],
           "sha256": files}
    if not control:
        out.write_text(json.dumps(res, indent=1, sort_keys=True))
    print(json.dumps({"files": len(files), "n_bad_seeds": len(bad), "counts": dict(counts)}, indent=1))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
