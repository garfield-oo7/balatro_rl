"""Key-structure diff: converted Python snapshot vs Rust-native snapshot (same seed string, same phase).
Usage: keydiff.py py.json rs.json"""
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3])
def walk(x, y, path, out):
    if isinstance(x, dict) and isinstance(y, dict):
        for k in sorted(set(x) | set(y)):
            if k not in x: out.append(f"MISSING in py  {path}.{k} (rs={json.dumps(y[k])[:80]})")
            elif k not in y: out.append(f"EXTRA in py    {path}.{k} (py={json.dumps(x[k])[:80]})")
            else: walk(x[k], y[k], f"{path}.{k}", out)
    elif isinstance(x, list) and isinstance(y, list):
        if x and y: walk(x[0], y[0], path + "[0]", out)
    elif type(x) != type(y) and not (isinstance(x, (int, float)) and isinstance(y, (int, float))):
        out.append(f"TYPE {path}: py={type(x).__name__} {json.dumps(x)[:60]} rs={type(y).__name__} {json.dumps(y)[:60]}")
out = []; walk(a, b, "$", out); print("\n".join(out)); print(len(out), "differences")
