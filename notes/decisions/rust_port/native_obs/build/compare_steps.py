"""Compare two record_steps.py recordings step by step (plan.md 3.1, amendment 10).

A is the reference (Python route), B the candidate (native, or the other wheel). Records are matched by (game k, step t).
Compared per step: every observation key's hash (and the raw bytes where both have them), the mask hash, the action
table hash, the action, reward repr, term, trunc, canonical info; per game: the resolved game seed; exceptions (type and
message). Output: the first difference per game naming the field, totals, and the class counts of A's flags.
--corrupt MODE applies one deliberate corruption to B in memory (negative control: the comparison must fail).
Usage: compare_steps.py A.jsonl.gz B.jsonl.gz [--corrupt obs_bit|obs_key|mask|table|info|reward|term|seed|exc] [--json OUT]"""
from __future__ import annotations

import argparse
import base64
import collections
import gzip
import hashlib
import json

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("a")
ap.add_argument("b")
ap.add_argument("--corrupt", default=None)
ap.add_argument("--skip", default="", help="comma list of fields not compared (e.g. ws when one side predates it)")
ap.add_argument("--json", default=None)
args = ap.parse_args()


def load(path):
    head, steps, seeds, excs = None, {}, {}, {}
    for line in gzip.open(path, "rt"):
        r = json.loads(line)
        if "header" in r:
            head = r
        elif "exc" in r:
            excs[r["k"]] = r
        elif "game_seed" in r:
            seeds[r["k"]] = r["game_seed"]
        else:
            steps[(r["k"], r["t"])] = r
    return head, steps, seeds, excs


ha, A, SA, EA = load(args.a)
hb, B, SB, EB = load(args.b)


def corrupt(mode):
    keys = sorted(B)
    tgt = B[keys[len(keys) // 2]]
    if mode == "obs_bit":
        raw_keys = [k for k in keys if "raw" in B[k]]
        tgt = B[raw_keys[len(raw_keys) // 2]]
        key = "global"
        dt, shape, b64 = tgt["raw"][key]
        arr = bytearray(base64.b64decode(b64))
        arr[37] ^= 1
        tgt["raw"][key] = [dt, shape, base64.b64encode(bytes(arr)).decode()]
        a = np.frombuffer(bytes(arr), dtype=np.dtype(dt)).reshape(shape)
        tgt["obs"][key] = hashlib.sha256(f"{key}|{a.dtype.str}|{a.shape}|".encode() + a.tobytes()).hexdigest()
    elif mode == "obs_key":
        k = sorted(tgt["obs"])[3]
        tgt["obs"][k] = "0" * 64
    elif mode == "mask":
        tgt["mask"] = "0" * 64
    elif mode == "table":
        tgt["table_h"] = "0" * 64
    elif mode == "info":
        tgt["info"]["__corrupt__"] = 1
    elif mode == "reward":
        tgt["r"] = repr(float(tgt["r"] or 0) + 1e-12)
    elif mode == "term":
        tgt["term"] = not tgt["term"]
    elif mode == "seed":
        k0 = sorted(SB)[len(SB) // 2]
        SB[k0] = str(SB[k0]) + "x"
    elif mode == "rng":
        tgt["ws"]["np_rng"][3] = int(tgt["ws"]["np_rng"][3]) ^ 1
    elif mode == "exc":
        EB[keys[0][0]] = {"k": keys[0][0], "t": 1, "exc": ["RuntimeError", "corrupt"]}
    else:
        raise SystemExit(f"unknown corruption {mode}")


if args.corrupt:
    corrupt(args.corrupt)

SKIP = set(filter(None, args.skip.split(",")))
FIELDS = ("a", "mask", "table_h", "r", "term", "trunc", "info", "ws")
first: dict[int, dict] = {}
diff_fields = collections.Counter()
n_cmp = 0
for key in sorted(set(A) | set(B)):
    k, t = key
    ra, rb = A.get(key), B.get(key)
    if ra is None or rb is None:
        diff_fields["missing_in_" + ("A" if ra is None else "B")] += 1
        first.setdefault(k, {"t": t, "field": "missing_in_" + ("A" if ra is None else "B")})
        continue
    n_cmp += 1
    bad = []
    for ok in sorted(set(ra["obs"]) | set(rb["obs"])):
        if ra["obs"].get(ok) != rb["obs"].get(ok):
            bad.append("obs." + ok)
    if "raw" in ra and "raw" in rb:
        for ok in ra["raw"]:
            if ra["raw"][ok] != rb["raw"].get(ok):
                bad.append("raw." + ok)
    for fld in FIELDS:
        if fld in SKIP:
            continue
        if ra.get(fld) != rb.get(fld):
            bad.append(fld)
    for b in bad:
        diff_fields[b] += 1
    if bad and k not in first:
        first[k] = {"t": t, "field": bad}
for k in sorted(set(SA) | set(SB)):
    if SA.get(k) != SB.get(k):
        diff_fields["game_seed"] += 1
        first.setdefault(k, {"t": 0, "field": "game_seed", "a": SA.get(k), "b": SB.get(k)})
for k in sorted(set(EA) | set(EB)):
    ea, eb = EA.get(k), EB.get(k)
    if (ea or {}).get("exc") != (eb or {}).get("exc") or (ea or {}).get("t") != (eb or {}).get("t"):
        diff_fields["exception"] += 1
        first.setdefault(k, {"t": (ea or eb)["t"], "field": "exception", "a": (ea or {}).get("exc"), "b": (eb or {}).get("exc")})

classes = collections.Counter()
for r in A.values():
    f = r.get("flags") or {}
    if f.get("facedown"):
        classes["facedown_in_play"] += 1
    if f.get("det") is False:
        classes["nondeterministic_board"] += 1
    if f.get("discard_drawn"):
        classes["discard_menu_drawn"] += 1
    if f.get("subsample"):
        classes["subsample"] += 1
    if f.get("blind") in ("bl_hook", "bl_final_bell", "bl_tooth"):
        classes[f["blind"]] += 1
    if "run/dead_end" in r["info"]:
        classes["dead_end"] += 1
    if "not_ported" in r["info"]:
        classes["not_ported"] += 1
    if r["term"] and r["trunc"]:
        classes["term_and_trunc"] += 1
classes["exceptions"] = len(EA)
res = {"a": args.a, "b": args.b, "route_a": ha.get("route"), "route_b": hb.get("route"), "corrupt": args.corrupt,
       "steps_compared": n_cmp, "games": len({k for k, _ in A}), "games_differing": len(first),
       "diff_fields": dict(diff_fields), "first_diff": {str(k): v for k, v in sorted(first.items())[:50]},
       "classes": dict(classes), "PASS": not first}
print(json.dumps(res, indent=1))
if args.json:
    json.dump(res, open(args.json, "w"), indent=1)
raise SystemExit(0 if res["PASS"] else 1)
