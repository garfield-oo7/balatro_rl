"""Regenerate the shop26 Stage C probe fixtures of this folder (scripts/shop26_probe.py, the readouts beside the gate).

    python tests/fixtures/shop26c/make_probe_fixtures.py exits --out-root ~/personal_projects/balatro_rl/jobs/shop26/run/out
    python tests/fixtures/shop26c/make_probe_fixtures.py boards

`exits` (read-only on the Kk out root): copies the s1 side files of EXIT_DEALS byte for byte into out/, and writes each
fixture cell's results.json trimmed to what the probe reads (the s1 agent's identity flags and its `s26_exits` rows for
the fixture deals). `boards`: the weak-board controls, weak_boards.json.gz, built from the committed 925554 state alone.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
OUT = HERE / "out"
AGENT = "shop13c_s1+ov2"
SIDE = f"side/{AGENT}_KkAO2"
#: probe deals whose exits with a copier on offer and no K trade are fixtures (926803: an unaffordable Blueprint at
#: Ante 1 and a full-board Blueprint at Ante 6)
EXIT_DEALS = {"KkAO2_rest": (926803,)}


def exits(out_root: Path) -> None:
    for cell, deals in EXIT_DEALS.items():
        for deal in deals:
            dst = OUT / cell / SIDE / f"{deal}.json.gz"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(out_root / cell / SIDE / f"{deal}.json.gz", dst)
    for cell in sorted(p.name for p in OUT.iterdir() if p.is_dir()):
        deals = {int(f.name.split(".")[0]) for f in (OUT / cell / SIDE).glob("*.json.gz")}
        res = json.loads((out_root / cell / "results.json").read_text())
        a = next(a for a in res["results"] if a["agent"] == AGENT)
        body = {"_note": f"trimmed from the Kk out root's {cell}/results.json by make_probe_fixtures.py",
                "results": [{"agent": AGENT, "arm": a["arm"], "identity": {"flags": a["identity"]["flags"]},
                             "s26_exits": [r for r in a["s26_exits"] if int(r["seed"]) in deals]}]}
        (OUT / cell / "results.json").write_text(json.dumps(body, indent=0, sort_keys=True) + "\n")
        print(cell, sorted(deals), len(body["results"][0]["s26_exits"]), "exit rows")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("exits")
    e.add_argument("--out-root", required=True)
    a = p.parse_args()
    exits(Path(a.out_root).expanduser())


if __name__ == "__main__":
    main()
