"""Check the Obsidian map in notes/map: every wikilink resolves, map links carry their path, every page is reachable.

Usage: python3 notes/map/check_links.py   (from anywhere; the vault is the repository root)
Exit 1 on any failure. Resolution follows Obsidian: a target with a slash is a path from the vault root, a bare name
is a root file or a unique basename anywhere in the vault. Folders starting with a dot are not part of the vault.
Links between map pages use the full path (notes/map/<page>), because other folders may hold pages with the same names.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

MAP = Path(__file__).resolve().parent
VAULT = MAP.parent.parent
LINK = re.compile(r"\[\[([^\]|#^]+)(?:[#^][^\]|]*)?(?:\|[^\]]*)?\]\]")
DASHES = ("—", "–")


def vault_md() -> list[Path]:
    out = []
    for root, dirs, files in os.walk(VAULT):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        out += [Path(root, f) for f in files if f.endswith(".md")]
    return out


def main() -> int:
    md = vault_md()
    by_name: dict[str, list[Path]] = {}
    for f in md:
        by_name.setdefault(f.stem.lower(), []).append(f)
    pages = sorted(MAP.glob("*.md"))
    problems: list[str] = []
    stems = {p.stem for p in pages}
    total = bad = 0
    graph: dict[str, set[str]] = {p.stem: set() for p in pages}
    for p in pages:
        text = p.read_text()
        for d in DASHES:
            if d in text:
                problems.append(f"{p.name}: contains a long dash")
        for line in text.splitlines():
            if line.lstrip().startswith("|") and "[[" in line:
                problems.append(f"{p.name}: wikilink inside a table row")
        for target in LINK.findall(text):
            total += 1
            t = target.strip()
            if Path(t).suffix and Path(t).suffix != ".md":
                bad += 1
                problems.append(f"{p.name}: non-md wikilink [[{t}]]")
                continue
            t = t.removesuffix(".md")
            if "/" in t:
                hit = VAULT / f"{t}.md"
                if not hit.is_file():
                    bad += 1
                    problems.append(f"{p.name}: missing [[{t}]]")
                elif hit.parent == MAP:
                    graph[p.stem].add(hit.stem)
                continue
            if t in stems:
                bad += 1
                problems.append(f"{p.name}: map link without its path [[{t}]]")
                continue
            if (VAULT / f"{t}.md").is_file():
                continue
            hits = by_name.get(t.lower(), [])
            if len(hits) != 1:
                bad += 1
                problems.append(f"{p.name}: [[{t}]] matches {len(hits)} files")
    seen, todo = set(), ["Home"]
    while todo:
        n = todo.pop()
        if n not in seen:
            seen.add(n)
            todo += graph.get(n, ())
    for p in pages:
        if p.stem not in seen:
            problems.append(f"not reachable from Home: {p.stem}")
    print(f"{len(pages)} map pages, {total} wikilinks, {total - bad} resolved")
    for x in problems:
        print("FAIL", x)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
