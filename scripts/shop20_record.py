"""shop20: record the validated production cells into data/shop20_lh4_951000/ (AGENTS.md "After every training run").

Usage: python scripts/shop20_record.py --validity VALIDITY.json --results RESULTS.json [--data-out DIR]

Refuses unless validity.json reports every gate PASS (validity, pins, prefix, loophole) and the results file's sha256
prefix equals the one validity.json was computed on. Writes the six cells (LH2AO and LH2AOa4 x shop13c_s1-s3, deals
951000-951799) with `rust_shop_panel.record` into a folder apart from the panel's data folder; never overwrites.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
ENTRY = "shop20 LH2AOa4 (LH v2 from Ante 4) vs LH2AO, shop13c finals, 951000-951799"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--validity", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--data-out", default=str(ROOT / "data" / "shop20_lh4_951000"))
    a = ap.parse_args()
    V = json.loads(Path(a.validity).read_text())
    text = json.dumps(V)
    if "FAIL" in text:
        print(f"REFUSED validity.json reports a failure\nrecord: nothing recorded")
        return 1
    rp = Path(a.results)
    digest = sha(rp)
    if digest[:16] not in text:
        print(f"REFUSED results sha256 {digest[:16]} is not the one validity.json names\nrecord: nothing recorded")
        return 1
    doc = json.loads(rp.read_text())
    results = doc["results"]
    cells = sorted((r["agent"], r["arm"]) for r in results)
    want = sorted((f"shop13c_s{k}+ov2", arm) for k in (1, 2, 3) for arm in ("LH2AO", "LH2AOa4"))
    if cells != want:
        print(f"REFUSED cells {cells} != {want}\nrecord: nothing recorded")
        return 1
    for r in results:
        seeds = sorted(int(x["seed"]) for x in r["rows"])
        if seeds != list(range(951000, 951800)):
            print(f"REFUSED {r['agent']} {r['arm']}: deals are not 951000-951799 once each\nrecord: nothing recorded")
            return 1
    import rust_shop_panel as rsp
    out = rsp.record(results, doc["thresholds"], ENTRY, out=Path(a.data_out), export_a=False)
    if sha(rp) != digest:
        print("ERROR the results file changed while recording")
        return 1
    print(f"recorded 6 cells into {out}; results {digest[:16]} unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
