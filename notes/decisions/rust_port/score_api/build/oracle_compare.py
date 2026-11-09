"""Compare two oracle recordings (oracle_record.sh output folders), tap file by tap file.

Per file: byte-equal or not (sha256), record counts by kind, and when the bytes differ a key -> outputs map:
  Scorer records keyed by (node, the scorer's live state_hash, view, board hand, caller hand, method, args, kw);
  env records keyed by (node, kind, ordinal within that node);
so a difference reads as "only in A", "only in B", or "same key, different output" (the first few printed).
Fields in IGNORE are left out of the comparison. Exit 0 when every file is byte-equal.
--skip-node PREFIX leaves out the records of tests whose node id starts with PREFIX (repeatable; e.g. a test file
only one side has); the files are then compared by content only.
Usage: oracle_compare.py DIR_A DIR_B [--ignore field,field] [--skip-node PREFIX]... [--json OUT]"""
from __future__ import annotations

import collections
import hashlib
import json
import sys
from pathlib import Path

a_dir, b_dir = Path(sys.argv[1]), Path(sys.argv[2])
ignore = set()
skip_nodes: list[str] = []
out_json = None
args = sys.argv[3:]
while args:
    k = args.pop(0)
    if k == "--ignore":
        ignore = set(args.pop(0).split(","))
    elif k == "--skip-node":
        skip_nodes.append(args.pop(0))
    elif k == "--json":
        out_json = args.pop(0)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def records(p: Path):
    with open(p) as f:
        for ln in f:
            r = json.loads(ln)
            if skip_nodes and r.get("node", "").startswith(tuple(skip_nodes)):
                continue
            for k in ignore:
                r.pop(k, None)
            yield r


def keyed(p: Path):
    """key -> list of outputs (in order), plus counts by kind."""
    inits, out, kinds, per_node = {}, collections.defaultdict(list), collections.Counter(), collections.Counter()
    for r in records(p):
        kinds[r["k"]] += 1
        if r["k"] == "init":
            inits[r["sc"]] = r
            key = ("init", r["node"], r["lh"], r["view"], json.dumps(r.get("arg_hand")))
            out[key].append({k: v for k, v in r.items() if k not in ("sc", "k", "node", "lh", "view", "arg_hand")})
        elif r["k"] in ("reset", "step"):
            per_node[r["node"], r["k"]] += 1
            out[(r["k"], r["node"], per_node[r["node"], r["k"]])].append({k: v for k, v in r.items() if k not in ("k", "node")})
        else:
            i = inits.get(r["sc"], {})
            key = (r["k"], r["node"], i.get("lh"), i.get("view"), json.dumps(i.get("hand")), json.dumps(i.get("arg_hand")),
                   json.dumps(r["args"]), json.dumps(r["kw"], sort_keys=True))
            out[key].append(r["out"])
    return out, kinds


report = {"files": {}}
ok = True
names = sorted({p.name for p in a_dir.glob("*.tap.jsonl")} | {p.name for p in b_dir.glob("*.tap.jsonl")})
for name in names:
    pa, pb = a_dir / name, b_dir / name
    row = {}
    if not pa.exists() or not pb.exists():
        row["missing"] = "A" if not pa.exists() else "B"
        ok = False
        report["files"][name] = row
        print(f"{name}: missing in {row['missing']}")
        continue
    row["sha_a"], row["sha_b"] = sha(pa), sha(pb)
    row["byte_equal"] = row["sha_a"] == row["sha_b"]
    if row["byte_equal"] and not ignore and not skip_nodes:
        n = sum(1 for _ in open(pa))
        row["records"] = n
        print(f"{name}: byte-equal, {n} records, sha256 {row['sha_a'][:16]}")
        report["files"][name] = row
        continue
    ma, ka = keyed(pa)
    mb, kb = keyed(pb)
    only_a = [k for k in ma if k not in mb]
    only_b = [k for k in mb if k not in ma]
    diff = [k for k in ma if k in mb and ma[k] != mb[k]]
    row.update(kinds_a=dict(ka), kinds_b=dict(kb), keys=len(ma), only_a=len(only_a), only_b=len(only_b), differ=len(diff),
               examples=[{"key": list(k), "a": ma[k][:2], "b": mb[k][:2]} for k in diff[:5]],
               only_a_examples=[list(k) for k in only_a[:5]], only_b_examples=[list(k) for k in only_b[:5]])
    same_content = not (only_a or only_b or diff)
    if not (row["byte_equal"] or same_content):
        ok = False
    print(f"{name}: byte_equal={row['byte_equal']} keys={len(ma)} only_a={len(only_a)} only_b={len(only_b)} "
          f"differ={len(diff)} kinds_a={dict(ka)} kinds_b={dict(kb)}")
    for e in row["examples"][:3]:
        print("   differ:", json.dumps(e)[:600])
    for e in row["only_a_examples"][:2]:
        print("   only A:", json.dumps(e)[:300])
    for e in row["only_b_examples"][:2]:
        print("   only B:", json.dumps(e)[:300])
    report["files"][name] = row
report["ok"] = ok
if out_json:
    Path(out_json).write_text(json.dumps(report, indent=1))
print("OK" if ok else "DIFFERENT")
sys.exit(0 if ok else 1)
