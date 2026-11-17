"""Stage 2 acceptance, Rust side (py-rust023, one core): every converted state under DATADIR loads with Game.from_dict
and re-exports unchanged (snap, every `off` variant, `nohist`), counted per top-level folder.
Usage: load_rs.py DATADIR OUT.json"""
import collections
import gzip
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "stage0" / "upstream_0ca1802"))
import canon  # noqa: E402
from jackdaw.core import Game  # noqa: E402

d, out = sys.argv[1], sys.argv[2]
res = {"loaded": collections.Counter(), "failed": collections.Counter(), "reexport_differs": collections.Counter(),
       "examples": []}
for root, _, fs in sorted(os.walk(d)):
    for fn in sorted(f for f in fs if f.endswith(".jsonl.gz")):
        p = os.path.join(root, fn)
        fam = os.path.relpath(p, d).split(os.sep)[0]
        with gzip.open(p, "rt") as f:
            for i, ln in enumerate(f):
                r = json.loads(ln)
                for k, s in [("snap", r.get("snap")), ("nohist", r.get("nohist")), *(r.get("off") or {}).items()]:
                    if not isinstance(s, dict):
                        continue
                    try:
                        conv = canon.from_json_compatible(s)
                        g = Game.from_dict(conv)
                    except Exception as e:  # noqa: BLE001
                        res["failed"][fam] += 1
                        if len(res["examples"]) < 20:
                            res["examples"].append([os.path.relpath(p, d), i, k, f"{type(e).__name__}: {str(e)[:200]}"])
                        continue
                    res["loaded"][fam] += 1
                    if canon.diff(conv, g.to_dict(), limit=1):
                        res["reexport_differs"][fam] += 1
summary = {k: (dict(sorted(v.items())) if isinstance(v, collections.Counter) else v) for k, v in res.items()}
summary["total_loaded"] = sum(res["loaded"].values())
summary["total_failed"] = sum(res["failed"].values())
summary["total_reexport_differs"] = sum(res["reexport_differs"].values())
json.dump(summary, open(out, "w"), indent=1, sort_keys=True)
print(json.dumps({k: summary[k] for k in ("total_loaded", "total_failed", "total_reexport_differs")}))
