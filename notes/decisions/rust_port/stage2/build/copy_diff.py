"""Textual diff of golden_py.py's copied walk loops against the frozen test functions (any Python; reads files only).
Usage: copy_diff.py"""
import ast, difflib, os
from pathlib import Path
HERE = Path(__file__).resolve().parent
FROZEN = Path(os.path.expanduser("~/.t3/worktrees/balatro_rl/pre-rust-port/tests"))


def funcs(path, names):
    src = Path(path).read_text()
    tree = ast.parse(src)
    lines = src.splitlines()
    return {n.name: lines[n.lineno - 1:n.end_lineno] for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names}


mine = funcs(HERE / "golden_py.py", ["golden_walk", "collect_obs", "collect_honest_obs"])
frozen = {**funcs(FROZEN / "test_pure_score.py", ["golden_walk", "collect_obs"]),
          **funcs(FROZEN / "test_honest_view.py", ["collect_honest_obs"])}
for name in ("golden_walk", "collect_obs", "collect_honest_obs"):
    d = list(difflib.unified_diff(frozen[name], mine[name], f"frozen:{name}", f"golden_py:{name}", lineterm="", n=0))
    print("\n".join(d) if d else f"{name}: identical")
