"""Stage 2 step 10: a regenerated case file against its Stage 1 original (any Python, reads files only).

Every record must be equal with `snap` / `snap_error` removed (ids, variants, phases, masks, cti, every config's table
and generator state, py_result, steps...), so the step 10 counts are on the same cases. The snap differences are
summarised by path class (paths with list indices as [*], sort ids by rank as tests/test_rs_support.norm_ids does).
Usage: regen_compare.py NEW.jsonl.gz OLD.jsonl.gz [OUT.json]"""
import collections
import gzip
import json
import re
import sys


def lines(p):
    with gzip.open(p, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def norm(d):
    d = json.loads(json.dumps(d))
    cards = [c for a in d["areas"].values() for c in a] + list(d.get("sim", {}).get("pending_deck_bottom", []))
    rank = {s: i for i, s in enumerate(sorted({c["sort_id"] for c in cards}))}
    for c in cards:
        c["sort_id"] = rank[c["sort_id"]]
    if d.get("pack"):
        d["pack"]["dealt"] = sorted(rank.get(x, -1) for x in d["pack"]["dealt"])
    d.get("sim", {}).pop("next_sort_id", None)
    return d


def paths(a, b, p="$"):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                yield f"{p}.{k}"
            else:
                yield from paths(a[k], b[k], f"{p}.{k}")
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            yield f"{p}[len]"
        for i, (x, y) in enumerate(zip(a, b)):
            yield from paths(x, y, f"{p}[{i}]")
    elif a != b:
        yield p


def main():
    new, old = sys.argv[1], sys.argv[2]
    out = {"new": new, "old": old, "records": 0, "other_field_diffs": [], "snap_differs": 0, "snap_errors_new": [],
           "snap_errors_old": 0, "path_classes": collections.Counter(), "by_variant": collections.Counter()}
    o = list(lines(old))
    n = list(lines(new))
    out["len"] = [len(n), len(o)]
    for a, b in zip(n, o):
        out["records"] += 1
        sa, sb = a.pop("snap", None), b.pop("snap", None)
        ea, eb = a.pop("snap_error", None), b.pop("snap_error", None)
        if a != b:
            out["other_field_diffs"].append([a.get("id"), sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))])
        if ea:
            out["snap_errors_new"].append([a.get("id"), a.get("variant"), ea])
        out["snap_errors_old"] += bool(eb)
        if (sa is None) != (sb is None):
            out["other_field_diffs"].append([a.get("id"), ["snap presence"]])
            continue
        if sa is None:
            continue
        ps = sorted({re.sub(r"\[\d+\]", "[*]", p) for p in paths(norm(sa), norm(sb))})
        if ps:
            out["snap_differs"] += 1
            out["by_variant"][str(a.get("variant") or a.get("family")).split(":")[0]] += 1
            for p in ps:
                out["path_classes"][p] += 1
    out["path_classes"] = dict(out["path_classes"].most_common())
    out["by_variant"] = dict(out["by_variant"].most_common())
    ok = out["len"][0] == out["len"][1] and not out["other_field_diffs"] and not out["snap_errors_new"]
    out["ok"] = ok
    s = json.dumps(out, indent=1)
    if len(sys.argv) > 3:
        open(sys.argv[3], "w").write(s)
    print(json.dumps({k: out[k] for k in ("new", "len", "records", "snap_differs", "ok")}),
          "other", out["other_field_diffs"][:3], "errors", out["snap_errors_new"][:3])
    print(" paths:", json.dumps(dict(list(out["path_classes"].items())[:25])))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
