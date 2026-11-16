"""shop21: record Stage B's validated cells into data/shop21_rao_952000/ (AGENTS.md "After every training run").

Usage: python scripts/shop21_record.py --validity VALIDITY_B.json --results RESULTS.json [--data-out DIR]

Structured checks only (Sol shop20 result r1 should-fix 3): the validity document must be `shop21_check validity`,
stage B, not a test block, status PASS with all four gates true, and its declared results sha256 must equal the
results file's full sha256. The six cells (LH2AOa4 and LH2RAOa4 x shop13c_s1-s3, deals 952000-952449 once each) are
written with `rust_shop_panel.record` into a folder apart from the panel's data folder; never overwrites. Stage A
(933150-933299) is a diagnostic and is not recorded here, as shop20's facts block was not.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
ENTRY = "shop21 LH2RAOa4 (LH2AOa4 + R, one score-checked joker replacement at Antes 4-6) vs LH2AOa4, shop13c finals, 952000-952449"
FIRST, N = 952000, 450
ARMS = ["LH2AOa4", "LH2RAOa4"]
AGENTS = [f"shop13c_s{k}+ov2" for k in (1, 2, 3)]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def refuse(msg: str) -> int:
    print(f"REFUSED {msg}\nrecord: nothing recorded")
    return 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--validity", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--data-out", default=str(ROOT / "data" / "shop21_rao_952000"))
    a = ap.parse_args()
    V = json.loads(Path(a.validity).read_text())
    if V.get("tool") != "shop21_check validity" or V.get("stage") != "B" or V.get("test_block") is not False:
        return refuse(f"validity document is not a Stage B production validity (tool {V.get('tool')}, stage {V.get('stage')})")
    gates = V.get("gates") or {}
    if V.get("status") != "PASS" or sorted(gates) != ["loophole", "pins", "prefix", "validity"] or not all(v is True for v in gates.values()):
        return refuse(f"validity status {V.get('status')}, gates {gates}")
    if list(V.get("seeds") or []) != [FIRST, FIRST + N]:
        return refuse(f"validity deals {V.get('seeds')} != [{FIRST}, {FIRST + N}]")
    rp = Path(a.results)
    digest = sha(rp)
    declared = [r.get("sha256") for r in V.get("results") or []]
    if declared != [digest]:
        return refuse(f"results sha256 {digest[:16]} is not the one validity.json declares ({declared})")
    import rust_shop_panel as rsp
    data = json.loads(rp.read_bytes())
    th, results = rsp.check_results_for_record(data, str(rp), AGENTS, ARMS, N, FIRST)
    out = rsp.record(results, th, ENTRY, out=Path(a.data_out), export_a=False)
    if sha(rp) != digest:
        print("ERROR the results file changed while recording")
        return 1
    print(f"recorded 6 cells into {out}; results {digest[:16]} unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
