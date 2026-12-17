"""Merge the classification pool's rows and refuter verdicts into decisions.tsv, then close the removal set.

Usage: python notes/decisions/disk/main_cleanup/consolidate.py WF_RESULT.json

Proposals: `remove-1a` (retired code and its tests), `remove-1c` (tests of kept code that only guard retired
behaviour), `remove-1b` (BATCH_1B, removed together with their reader_audit.tsv rows). A row is removable when its
classifier said retired, its refuter confirmed it (or it is in BATCH_1B), and no kept file still needs it: a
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


# Retired files held only by their rows in reader_audit.tsv (the refuters' reason), plus the test that tests only
# panel_compare. They go together with those rows, if the closure below lets them.
BATCH_1B = {"scripts/panel_compare.py", "tests/test_panel_compare.py", "scripts/round30_block_scan.py",
            "scripts/shop06_check.py", "scripts/shop20_board_facts.py", "scripts/shop20_facts.py", "tests/test_round29.py",
            "tests/test_shop06_check.py", "tests/test_shop07_ao.py", "tests/test_shop09_check.py",
            "tests/test_shop10_check.py", "tests/test_shop26c_close.py",
            "tests/test_shop06_af.py"}  # test_shop06_af: held by test_shop07_ao, so it goes only with 1b

# Files that planned work on a2-two-step-tarot cites by name (found by grepping every file a2 adds or changes).
PLANNED = {"tests/test_pure_score.py": "a2 notes/decisions/v3/two_step_tarot/build_plan.md:233 (Play order) requires it",
           "tests/test_rs_c2_inplay.py": "a2 notes/decisions/v3/two_step_tarot/build_plan.md:233 (Play order) requires it"}


def gz_pinned():
    """(paths frozen.tsv lists, paths reader_audit.tsv names)."""
    out = []
    for name in ("frozen.tsv", "reader_audit.tsv"):
        paths = set()
        with open(GZ / name) as f:
            for row in csv.reader(f, delimiter="\t"):
                paths.update(c.split(":")[0] for c in row if c.startswith(("scripts/", "tests/", "logs/", "notes/")))
        out.append(paths)
    return tuple(out)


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

    frozen, audit = gz_pinned()
    remove = {p for p, r in rows.items() if r["class"] == "retired" and r["verdict"] == "retired-confirmed"
              and r["batch"] != "B4-kept-code" and p in inv}
    remove |= {p for p in BATCH_1B if p in inv}
    why = dict(PLANNED)
    remove -= set(PLANNED)
    for p in remove & frozen:
        why[p] = "notes/decisions/data_csv_gz/frozen.tsv lists it; minimum test 6 asserts every frozen path exists"
    remove -= frozen
    for p in (remove & audit) - BATCH_1B:
        why[p] = "rows in notes/decisions/data_csv_gz/reader_audit.tsv name it; minimum test 6"
    remove -= audit - BATCH_1B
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

    def proposal(p: str, r: dict) -> str:
        if p in remove:
            return "remove-1b" if p in BATCH_1B else "remove-1c" if r["batch"] == "B3-tests-kept-code" else "remove-1a"
        if r["batch"] == "B4-kept-code" and r["class"] == "retired":
            return "second-pass"
        return "keep-pinned" if r["class"] == "retired" or p in PLANNED else r["class"]

    with open(HERE / "decisions.tsv", "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(("path", "proposal", "class", "refuter", "purpose", "evidence", "held_by", "batch"))
        for p in sorted(rows):
            r = rows[p]
            held = why.get(p) or r["blocker_to_removal"] or (r["verdict_reason"] if r["verdict"] not in ("", "retired-confirmed") else "")
            w.writerow((p, proposal(p, r), r["class"], r["verdict"], r["purpose"], r["evidence"], held, r["batch"]))
    for name in ("remove-1a", "remove-1b", "remove-1c"):
        (HERE / f"{name}.txt").write_text("".join(f"{p}\n" for p in sorted(rows) if proposal(p, rows[p]) == name))
    counts = {}
    for p, r in rows.items():
        k = (p.split("/")[0] if p in inv else "area", proposal(p, r))
        counts[k] = counts.get(k, 0) + 1
    for k in sorted(counts):
        print(*k, counts[k])
    dropped = sorted(BATCH_1B - remove)
    print("batch 1b files held back by the closure:", [(p, why.get(p)) for p in dropped])
    missing = sorted(set(inv) - set(rows))
    print("inventory rows with no classification:", missing)


if __name__ == "__main__":
    main()
