"""Remove whole top-level functions from a test file, by name. Usage: drop_tests.py FILE NAME... ; prints what went."""
import ast
import sys
from pathlib import Path

path, names = Path(sys.argv[1]), set(sys.argv[2:])
src = path.read_text()
lines = src.splitlines(keepends=True)
tree = ast.parse(src)
cut = []
for node in tree.body:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
        start = min([node.lineno] + [d.lineno for d in node.decorator_list]) - 1
        end = node.end_lineno
        while end < len(lines) and not lines[end].strip():
            end += 1
        cut.append((start, end, node.name))
missing = names - {c[2] for c in cut}
assert not missing, f"not found: {missing}"
for start, end, _ in sorted(cut, reverse=True):
    del lines[start:end]
path.write_text("".join(lines))
print(path.name, "dropped:", ", ".join(sorted(c[2] for c in cut)))
