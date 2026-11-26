"""Compare a fresh panel job with a recorded shop_baseline folder, field by field (shop05 plan step 2, acceptance).

    panel_compare.py --results runs/shop05_panels/acceptance/results.json --baseline data/jackdaw_0.2.3/shop_baseline \
                     [--agents shop04c_s1 shop04c_s2 shop04c_s3] [--arm A] [--seeds 300 --seed-offset 100000]

For each agent, the job `<agent>`/`<arm>` in results.json (rust_shop_panel.py --out, not --record) is checked against
`<baseline>/<agent>+ownshop/` (arm A) or `<agent>+shop<arm>/`:
- deals: exactly one row per deal of the range, no duplicates, none missing or extra (both sides);
- runs.csv: every recorded column, per deal (the new row may add columns; listed, not compared);
- events.csv, hand_events.csv: every recorded column, in order, per deal;
- visits.csv: every recorded column except the timing fields `valuation_seconds` and `decision_seconds`, in order,
  per deal; new visit fields (shop05's `rule_actions`) must be 0 for arm A;
- identity: model sha256, engine and flags equal; new identity keys (shop05's `bell_guard`) listed.
Values are compared as the CSV writer writes them (str of the Python value). Exit 1 on any difference; the report names
the first differences per file. Nothing is written into the baseline.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import raw_files as rf  # noqa: E402

TIMING = {"valuation_seconds", "decision_seconds"}
NEW_VISIT_ZERO = {"rule_actions"}


def _csv(path: Path) -> list[dict]:
    return list(csv.DictReader(rf.open_text(path))) if rf.exists(path) else []


def _s(v) -> str:
    return "" if v is None else str(v)


def _by_seed(rows: list[dict]) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = defaultdict(list)
    for r in rows:
        out[int(r["seed"])].append(r)
    return out


def compare_job(job: dict, folder: Path, seeds: range) -> list[str]:
    bad: list[str] = []
    want = set(seeds)

    def note(msg: str) -> None:
        if len(bad) < 40:
            bad.append(msg)

    rec_runs = _csv(folder / "runs.csv")
    for side, rows in (("new", job["rows"]), ("recorded", rec_runs)):
        got = [int(r["seed"]) for r in rows]
        if len(got) != len(set(got)):
            note(f"{side} runs: duplicate deals")
        if set(got) != want:
            note(f"{side} runs: deals {len(set(got) - want)} extra, {len(want - set(got))} missing")
    new_runs = {int(r["seed"]): r for r in job["rows"]}
    cols = list(rec_runs[0]) if rec_runs else []
    extra_cols = sorted(set(job["rows"][0]) - set(cols) - {"visits"}) if job["rows"] else []
    for r in rec_runs:
        n = new_runs.get(int(r["seed"]))
        if n is None:
            continue
        for c in cols:
            if _s(n.get(c)) != r[c]:
                note(f"runs deal {r['seed']} {c}: new {_s(n.get(c))!r} recorded {r[c]!r}")
    rec_v = _by_seed(_csv(folder / "visits.csv"))
    new_v = {int(r["seed"]): r["visits"] for r in job["rows"]}
    for name, rec_side, new_side in (("events.csv", _by_seed(_csv(folder / "events.csv")), _by_seed(job["events"])),
                                     ("hand_events.csv", _by_seed(_csv(folder / "hand_events.csv")), _by_seed(job["hand_events"])),
                                     ("visits.csv", rec_v, new_v)):
        for side, keys in (("new", set(new_side)), ("recorded", set(rec_side))):
            stray = sorted(keys - want)
            if stray:
                note(f"{side} {name}: rows for deals outside the range, e.g. {stray[:3]}")
    for name, key in (("events.csv", "events"), ("hand_events.csv", "hand_events")):
        rec = _by_seed(_csv(folder / name))
        new = _by_seed(job[key])
        rcols = list(next(iter(rec.values()))[0]) if rec else []
        for s in want:
            a, b = new.get(s, []), rec.get(s, [])
            if len(a) != len(b):
                note(f"{name} deal {s}: {len(a)} new vs {len(b)} recorded rows")
                continue
            for k, (x, y) in enumerate(zip(a, b)):
                diff = [c for c in rcols if _s(x.get(c)) != y[c]]
                if diff:
                    note(f"{name} deal {s} row {k}: {diff[0]} new {_s(x.get(diff[0]))!r} recorded {y[diff[0]]!r}")
                    break
    vcols = [c for c in (list(next(iter(rec_v.values()))[0]) if rec_v else []) if c not in TIMING and c != "seed"]
    for s in want:
        a = new_runs[s]["visits"] if s in new_runs else []
        b = rec_v.get(s, [])
        if len(a) != len(b):
            note(f"visits deal {s}: {len(a)} new vs {len(b)} recorded")
            continue
        for k, (x, y) in enumerate(zip(a, b)):
            diff = [c for c in vcols if _s(x.get(c)) != y[c]]
            if diff:
                note(f"visits deal {s} visit {k}: {diff[0]} new {_s(x.get(diff[0]))!r} recorded {y[diff[0]]!r}")
                break
            nz = [c for c in NEW_VISIT_ZERO if x.get(c, 0) != 0] if job["arm"] == "A" else []
            if nz:
                note(f"visits deal {s} visit {k}: arm A with {nz[0]} = {x[nz[0]]}")
    ident = json.loads((folder / "identity.json").read_text())
    for k in ("model_sha256", "engine", "flags", "obs"):     # shop09: "obs" (version, digest) absent on v1: None == None
        if job["identity"].get(k) != ident.get(k):
            note(f"identity {k}: new {job['identity'].get(k)} recorded {ident.get(k)}")
    added = sorted(set(job["identity"]) - set(ident))
    print(f"  {job['agent']} {job['arm']}: runs columns compared {len(cols)} (new only: {extra_cols}); event columns "
          f"compared; visit columns compared {len(vcols)} (timing excluded: {sorted(TIMING)}); new identity keys {added} "
          f"= {[job['identity'][k] for k in added]}")
    return bad


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--results", required=True)
    p.add_argument("--baseline", required=True)
    p.add_argument("--agents", nargs="+", required=True, help="every copy to check; a copy missing from results fails")
    p.add_argument("--arm", default="A")
    p.add_argument("--seeds", type=int, default=300)
    p.add_argument("--seed-offset", type=int, default=100_000)
    a = p.parse_args()
    res = json.load(open(a.results))["results"]
    seeds = range(a.seed_offset, a.seed_offset + a.seeds)
    agents = a.agents
    failed = False
    for agent in agents:
        jobs = [r for r in res if r["agent"] == agent and r["arm"] == a.arm]
        if len(jobs) != 1:
            print(f"{agent} {a.arm}: {len(jobs)} jobs in {a.results}")
            failed = True
            continue
        folder = Path(a.baseline) / (f"{agent}+ownshop" if a.arm == "A" else f"{agent}+shop{a.arm}")
        bad = compare_job(jobs[0], folder, seeds)
        print(f"{agent} {a.arm} vs {folder}: {'IDENTICAL' if not bad else 'DIFFERS'} ({len(jobs[0]['rows'])} deals)")
        for b in bad:
            print("    " + b)
        failed |= bool(bad)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
