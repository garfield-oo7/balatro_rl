"""Code inventory for the 17 Dec 2026 main clean-up: what current work needs, and what could leave the tree.

Usage: python notes/decisions/disk/main_cleanup/inventory.py [--ref HEAD] [--a2 a2-two-step-tarot] [--out DIR]

Reads two refs, one file at a time, through `git cat-file --batch` (no checkout, no `git grep` over refs; about 80 MB
and 5 s). Writes to DIR:
- edges.tsv: importer, imported, kind (`import`, or `fileref` when the text names `<stem>.py`/`<stem>.sh`), level
  (`module` or `function` for an import).
- code_inventory.tsv: one row per .py/.sh file under scripts/ and tests/ with its machine class:
  - `keep-root`: current work (ROOTS, the fingerprint files, tests/test_v3_*, a script that reads old results with
    --summary-only or --record-from) or a file the a2 branch changes (deleting it would conflict with a2's merge);
  - `keep-imported`: a keep file imports it, on this ref or on a2;
  - `pinned`: a candidate that a kept scripts/ or tests/ file still imports or names (`pinned_by` says which);
  - `candidate`: nothing kept imports or names it. Scripts: every script that is not kept. Tests: a test that imports
    or names a candidate script, or whose name marks a closed experiment (RETIRED_TEST).
  Candidates and pins are settled by a fixpoint: a candidate stays a candidate only while every scripts/ or tests/
  file that imports or names it is itself a candidate.
- area_inventory.tsv: one row per folder outside scripts/ and tests/ (file count, last commit).
"""
from __future__ import annotations

import argparse
import ast
import csv
import re
import subprocess
from collections import defaultdict, deque
from pathlib import Path

CODE_DIRS = ("scripts/", "tests/", "logs/", "notes/")
CODE_FILES = ("scripts/", "tests/")
FILEREF = re.compile(r"\b([A-Za-z0-9_]+)\.(py|sh)\b")

# Current and planned work (v3 networks, the No-AO baseline, record readers, the minimum test list).
ROOTS = (
    "scripts/v3_train.py", "scripts/v3_eval.py", "scripts/v3_policy.py", "scripts/v3_shapes.py",
    "scripts/train_ppo_baseline.py", "scripts/native_env.py", "scripts/native_vec_env.py",
    "scripts/build_results_page.py", "scripts/ao_check.py", "scripts/finalize_panel.py",
    "scripts/raw_files.py", "scripts/gzip_data_csv.py", "scripts/disk_report.py", "scripts/machine.py",
    "tests/conftest.py", "tests/test_ao_rule.py", "tests/test_data_csv_gz.py", "tests/closed_round_digest.py",
)
# public_view.V2_SOURCES: hashed into public_view.digest(); never edited, so their imports are a hard floor.
V2_SOURCES = ("public_view.py", "hand_features.py", "honest_view.py", "discard_menu.py", "hand_combos.py",
              "compat_env.py", "rust_shop_view.py", "obs_exposure.py", "evaluate.py", "balatro_wrappers.py",
              "rust_score.py", "rust_view.py")
ROOT_PREFIXES = ("tests/test_v3_",)
RECORD_FLAGS = ("--summary-only", "--record-from")
# Tests named after a closed experiment: rounds 24-34, shop01-shop26, run08-run10, ft01, slot01, teacher01, gapw01, c3.
RETIRED_TEST = re.compile(r"^tests/test_(round\d+|shop\d+|run\d+|ft01|slot|teacher|c3_|gap_|train_bc|shop_labels)")


def git(*args: str) -> str:
    return subprocess.run(("git",) + args, check=True, capture_output=True, text=True).stdout


def code_paths(ref: str) -> list:
    names = git("ls-tree", "-r", "--name-only", ref).splitlines()
    return [p for p in names if p.startswith(CODE_DIRS) and p.endswith((".py", ".sh"))]


def read_blobs(ref: str, paths: list):
    """Yield (path, text) one file at a time through one `git cat-file --batch` process."""
    proc = subprocess.Popen(("git", "cat-file", "--batch"), stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        for p in paths:
            proc.stdin.write(f"{ref}:{p}\n".encode())
            proc.stdin.flush()
            header = proc.stdout.readline().split()
            if header[-1] == b"missing":
                continue
            data = proc.stdout.read(int(header[2]))
            proc.stdout.read(1)
            yield p, data.decode("utf-8", "replace")
    finally:
        proc.stdin.close()
        proc.wait()


def module_map(paths: list) -> dict:
    """Bare module name -> path, for the import roots that tests and scripts put on sys.path."""
    out = {}
    for p in paths:
        if p.endswith(".py") and p.startswith(CODE_FILES):
            out.setdefault(Path(p).stem, p)
    return out


def function_level_imports(tree: ast.AST) -> set:
    inner = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for sub in ast.walk(node):
                if isinstance(sub, (ast.Import, ast.ImportFrom)):
                    inner.add(id(sub))
    return inner


def edges_of(path: str, text: str, mods: dict, names: dict) -> set:
    """{(target, kind, level)} for one file."""
    found = set()
    imported = set()
    if path.endswith(".py"):
        try:
            tree = ast.parse(text)
        except SyntaxError:
            tree = None
        if tree is not None:
            inner = function_level_imports(tree)
            for node in ast.walk(tree):
                heads = []
                if isinstance(node, ast.Import):
                    heads = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    heads = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
                level = "function" if id(node) in inner else "module"
                for h in heads:
                    parts = h.split(".")
                    for cand in (parts[0], parts[-1]):
                        if cand in mods and mods[cand] != path:
                            found.add((mods[cand], "import", level))
                            imported.add(mods[cand])
    for m in FILEREF.finditer(text):
        for target in names.get(f"{m.group(1)}.{m.group(2)}", ()):
            if target != path and target.startswith(CODE_FILES) and target not in imported:
                found.add((target, "fileref", ""))
    return found


def graph(ref: str):
    paths = code_paths(ref)
    mods = module_map(paths)
    names = defaultdict(list)
    for p in paths:
        names[Path(p).name].append(p)
    edges, lines, record_readers = {}, {}, set()
    for p, text in read_blobs(ref, paths):
        edges[p] = edges_of(p, text, mods, names)
        lines[p] = text.count("\n")
        if p.startswith("scripts/") and any(flag in text for flag in RECORD_FLAGS):
            record_readers.add(p)
    return paths, edges, lines, record_readers


def reach(roots, edges) -> dict:
    """path -> the root that reaches it through import edges (breadth first)."""
    seen = {}
    for r in roots:
        if r not in edges or r in seen:
            continue
        seen[r] = r
        q = deque([r])
        while q:
            cur = q.popleft()
            for tgt, kind, _ in edges.get(cur, ()):
                if kind == "import" and tgt not in seen:
                    seen[tgt] = r
                    q.append(tgt)
    return seen


def last_touched(ref: str, prefixes) -> dict:
    """path -> date of the last commit on ref that touched it (one git log pass)."""
    out, date = {}, None
    for line in git("log", "--format=@%cs", "--name-only", ref, "--", *prefixes).splitlines():
        if line.startswith("@"):
            date = line[1:]
        elif line and line not in out:
            out[line] = date
    return out


def short(items, n: int = 10) -> str:
    items = sorted(items)
    return " ".join(items[:n]) + (f" (+{len(items) - n})" if len(items) > n else "")


def roots_for(paths, record_readers, a2_status) -> list:
    pset = set(paths)
    out = [p for p in ROOTS if p in pset]
    out += [f"scripts/{n}" for n in V2_SOURCES if f"scripts/{n}" in pset]
    out += sorted(p for p in paths if p.startswith(ROOT_PREFIXES))
    out += sorted(record_readers)
    out += sorted(p for p in paths if p in a2_status)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="HEAD")
    ap.add_argument("--a2", default="a2-two-step-tarot")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent))
    a = ap.parse_args()

    a2_status = {}
    for row in git("diff", "--name-status", f"{a.ref}...{a.a2}").splitlines():
        st, *ps = row.split("\t")
        a2_status[ps[-1]] = st[0]
        if st[0] == "R":
            a2_status[ps[0]] = "R"

    paths, edges, lines, readers = graph(a.ref)
    a2_paths, a2_edges, _, a2_readers = graph(a.a2)
    main_roots = roots_for(paths, readers, a2_status)
    a2_roots = roots_for(a2_paths, a2_readers, a2_status)
    kept_main, kept_a2 = reach(main_roots, edges), reach(a2_roots, a2_edges)
    root_set = set(main_roots)

    users = defaultdict(set)  # target -> scripts/ and tests/ files that import or name it
    for src, tgts in edges.items():
        if src.startswith(CODE_FILES):
            for tgt, _, _ in tgts:
                users[tgt].add(src)

    code = [p for p in paths if p.startswith(CODE_FILES)]
    kept = {p for p in code if p in kept_main or p in kept_a2}
    scripts_out = {p for p in code if p.startswith("scripts/") and p not in kept}
    tests_out = {p for p in code if p.startswith("tests/") and p not in kept and p not in root_set and (
        RETIRED_TEST.match(p) or any(t in scripts_out for t, _, _ in edges.get(p, ())))}
    cand = scripts_out | tests_out
    pinned = {}
    changed = True
    while changed:
        changed = False
        for c in sorted(cand):
            live = {u for u in users[c] if u not in cand}
            if live:
                pinned[c] = live
                cand.discard(c)
                changed = True

    touched = last_touched(a.ref, CODE_DIRS)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "edges.tsv", "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(("importer", "imported", "kind", "level"))
        for src in sorted(edges):
            for tgt, kind, level in sorted(edges[src]):
                w.writerow((src, tgt, kind, level))
    with open(out / "code_inventory.tsv", "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(("path", "machine_class", "lines", "last_commit", "a2_change", "kept_via_root", "pinned_by",
                    "importers", "named_by"))
        for p in sorted(code):
            if p in root_set:
                cls = "keep-root"
            elif p in kept:
                cls = "keep-imported"
            elif p in cand:
                cls = "candidate"
            elif p in pinned:
                cls = "pinned"
            else:
                cls = "keep-other"  # a test of kept code
            imps = {s for s, ts in edges.items() if any(t == p and k == "import" for t, k, _ in ts)}
            nams = {s for s, ts in edges.items() if any(t == p and k == "fileref" for t, k, _ in ts)}
            w.writerow((p, cls, lines.get(p, 0), touched.get(p, ""), a2_status.get(p, ""),
                        kept_main.get(p) or kept_a2.get(p, ""), short(pinned.get(p, ())), short(imps), short(nams)))

    all_paths = git("ls-tree", "-r", "--name-only", a.ref).splitlines()
    areas = defaultdict(int)
    for p in all_paths:
        if p.startswith(CODE_FILES):
            continue
        parts = p.split("/")
        depth = 3 if p.startswith(("notes/decisions/", "data/")) else 2
        areas["/".join(parts[:depth]) if len(parts) > depth else (parts[0] if len(parts) > 1 else p)] += 1
    area_dates = last_touched(a.ref, sorted({k.split("/")[0] for k in areas}))
    with open(out / "area_inventory.tsv", "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(("area", "files", "last_commit", "a2_changes"))
        for area in sorted(areas):
            last = max((d for q, d in area_dates.items() if q == area or q.startswith(area + "/")), default="")
            a2n = sum(1 for q in a2_status if q == area or q.startswith(area + "/"))
            w.writerow((area, areas[area], last, a2n))

    counts = defaultdict(int)
    for p in code:
        counts[(p.split("/")[0], "keep" if p in kept or p in root_set else
                "candidate" if p in cand else "pinned" if p in pinned else "keep-other")] += 1
    print(" ".join(f"{k[0]}:{k[1]}={v}" for k, v in sorted(counts.items())))
    only_a2 = sorted(set(kept_a2) - set(kept_main))
    only_main = sorted(set(kept_main) - set(kept_a2))
    print(f"kept only through a2: {short(only_a2)}\nkept only through main: {short(only_main)}")


if __name__ == "__main__":
    main()
