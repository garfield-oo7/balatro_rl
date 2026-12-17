"""Merge the classification pool's rows and refuter verdicts into decisions.tsv, then close the removal set.

Usage: python notes/decisions/disk/main_cleanup/consolidate.py WF_RESULT.json

A row is `remove-now` when its classifier said retired, its refuter confirmed it, and no kept file still needs it: a
kept scripts/ or tests/ file importing it (any level), a kept test naming it (tests read, copy or run files by name),
or a data_csv_gz record row (frozen.tsv, reader_audit.tsv) that minimum test 6 checks. The check repeats until the set
stops changing. Batch B4 (code the v3 path still imports) has no refuter and becomes `second-pass`.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
GZ = ROOT / "notes/decisions/data_csv_gz"


def gz_pinned() -> set:
    out = set()
    for name in ("frozen.tsv", "reader_audit.tsv"):
        with open(GZ / name) as f:
            for row in csv.reader(f, delimiter="\t"):
                out.update(c for c in row if c.startswith(("scripts/", "tests/", "logs/", "notes/")))
    return out


def code_strings(path: str) -> str:
    """The string constants a file uses as values (docstrings and comments left out), joined."""
    import ast
    tree = ast.parse((ROOT / path).read_text())
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docs.add(id(first.value))
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            docs.add(id(node.value))
    return "\n".join(n.value for n in ast.walk(tree)
                     if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs)


def main() -> None:
    res = json.load(open(sys.argv[1]))
    res = res["result"] if isinstance(res, dict) else res
    rows = {}
    for b in res:
        verdicts = {v["path"]: v for v in (b.get("verdicts") or [])}
        for r in b["rows"] or []:
            v = verdicts.get(r["path"])
            rows[r["path"]] = dict(r, batch=b["key"], verdict=v["verdict"] if v else "",
                                   verdict_reason=v["reason"] if v else "")
    inv = {r["path"]: r for r in csv.DictReader(open(HERE / "code_inventory.tsv"), delimiter="\t")}
    edges = list(csv.DictReader(open(HERE / "edges.tsv"), delimiter="\t"))
    gz = gz_pinned()

    remove = {p for p, r in rows.items() if r["class"] == "retired" and r["verdict"] == "retired-confirmed"
              and r["batch"] != "B4-kept-code" and p in inv}
    why = {}
    for p in remove & gz:
        why[p] = "a data_csv_gz record row (frozen.tsv or reader_audit.tsv) names it; minimum test 6"
    remove -= gz
    changed = True
    while changed:
        changed = False
        for e in edges:
            src, tgt = e["importer"], e["imported"]
            if tgt in remove and src in inv and src not in remove:
                if e["kind"] == "import" or (src.endswith(".py") and Path(tgt).name in code_strings(src)) or (
                        src.endswith(".sh") and Path(tgt).name in (ROOT / src).read_text()):
                    why[tgt] = f"kept {src} {'imports' if e['kind'] == 'import' else 'names'} it"
                    remove.discard(tgt)
                    changed = True

    with open(HERE / "decisions.tsv", "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(("path", "proposal", "class", "refuter", "purpose", "evidence", "held_by", "batch"))
        for p in sorted(rows):
            r = rows[p]
            if p in remove:
                prop = "remove-now"
            elif r["batch"] == "B4-kept-code" and r["class"] == "retired":
                prop = "second-pass"
            elif r["class"] == "retired":
                prop = "keep-pinned"
            else:
                prop = r["class"]
            held = why.get(p) or r["blocker_to_removal"] or (r["verdict_reason"] if r["verdict"] not in ("", "retired-confirmed") else "")
            w.writerow((p, prop, r["class"], r["verdict"], r["purpose"], r["evidence"], held, r["batch"]))
    counts = {}
    for p, r in rows.items():
        k = (p.split("/")[0] if p in inv else "area",
             "remove-now" if p in remove else "second-pass" if r["batch"] == "B4-kept-code" and r["class"] == "retired"
             else "keep-pinned" if r["class"] == "retired" else r["class"])
        counts[k] = counts.get(k, 0) + 1
    for k in sorted(counts):
        print(*k, counts[k])
    missing = sorted(set(inv) - set(rows))
    print("inventory rows with no classification:", missing)


if __name__ == "__main__":
    main()
