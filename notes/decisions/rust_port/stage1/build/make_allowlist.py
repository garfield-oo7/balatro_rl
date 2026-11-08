"""Stage 1 step 7 finish: write tests/test_rs_allowlist.py's ALLOWLIST from label_events.py's labelled events.
src = "report" when the classify report's scan (classify/out/scan_*.json) has its hand-checked first divergence on the
same tape at the same t; otherwise "notes_7" (checked in the step 7 finish, notes_7.md).
Usage: python3 make_allowlist.py LABELLED.json [...] > allowlist_body.py"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
rep = {}
for f in ("scan_p1.json", "scan_deep.json"):
    for r in json.load(open(os.path.join(HERE, "..", "classify", "out", f))):
        if r["first_divergence"]:
            rep[r["tape"].removesuffix(".jsonl.gz")] = r["first_divergence"]["t"]
rows = [x for f in sys.argv[1:] for x in json.load(open(f))]
bad = [x for x in rows if "UNEXPLAINED" in x["label"]]
assert not bad, bad
by = {}
for x in rows:
    by.setdefault(x["tape"], []).append(x)
print("ALLOWLIST: dict[str, list[dict]] = {")
for tape in sorted(by):
    print(f"    {tape!r}: [")
    for x in by[tape]:
        src = "report" if rep.get(tape) == x["t"] else "notes_7"
        print(f"        {{\"t\": {x['t']}, \"sig\": {json.dumps(x['sig'])}, \"label\": {x['label']!r}, \"src\": {src!r}}},")
    print("    ],")
print("}")
