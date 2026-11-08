"""PROTOTYPE probe (Rust 0.2.3 venv): replay one XFER step of a converter walk and show the diff.
Usage: probe.py WALK.jsonl [--t T | --phase P --action A] [--paths p1,p2] [--all]
Prints, for each matching step, the grouped XFER diff (left = Rust after, right = conv(Python after)),
and for each --paths JSONPath-ish dotted key the values before / rust-after / python-after."""
import argparse, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "upstream_0ca1802"))
import canon
from jackdaw.core import Game

ap = argparse.ArgumentParser()
ap.add_argument("walk"); ap.add_argument("--t", type=int); ap.add_argument("--phase"); ap.add_argument("--action")
ap.add_argument("--paths", default=""); ap.add_argument("--all", action="store_true")
a = ap.parse_args()
rows = [json.loads(l) for l in open(a.walk)]

def get(d, path):
    for k in path.split("."):
        if isinstance(d, list): d = d[int(k)] if k.lstrip("-").isdigit() else [x.get(k) if isinstance(x, dict) else x for x in d]
        elif isinstance(d, dict): d = d.get(k, "<missing>")
        else: return "<n/a>"
    return d

for i, r in enumerate(rows[:-1]):
    ph, act = r["snap"]["phase"], r["action"]
    if a.t is not None and r["t"] != a.t: continue
    if a.phase and ph != a.phase: continue
    if a.action and act[0] != a.action: continue
    before = canon.from_json_compatible(r["snap"]); nxt = canon.from_json_compatible(rows[i + 1]["snap"])
    g = Game.from_dict(before); g.step(act); ra = g.to_dict()
    d = canon.diff(ra, nxt, limit=200)
    if not d and not a.all: continue
    print(f"--- t={r['t']} {ph} {act} -> py {rows[i+1]['snap']['phase']} rust {ra['phase']}")
    for ln in d[:60]: print("   ", ln[:220])
    for p in filter(None, a.paths.split(",")):
        print(f"   [{p}] before={json.dumps(get(r['snap'], p))[:200]} rust={json.dumps(canon.to_json_compatible(get(ra, p)))[:200]} py={json.dumps(get(rows[i+1]['snap'], p))[:200]}")
