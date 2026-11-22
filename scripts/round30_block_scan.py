"""Round 30 Stage F, F1 pre-read block check: scan files on one machine for deal numbers inside a block, number ranges
that overlap it, and seed offsets just below it (facts_plan.md section 2, F1 "Blocks"; the round29/facts/data_facts.py
Q7 method, widened from committed text to every text or gzip file under the given roots, and to path names).

Stdlib only and Python 3.9 compatible, so the same file runs on the Mac by `ssh mac python3 - ... < this file`.
A read, not a game: it opens files, never the engine.

    python3 round30_block_scan.py --lo 983000 --hi 985999 ROOT... [--files-from LIST]

Prints one JSON document: the roots, files and bytes scanned per root, files that could not be read (each one is an
unresolved file, not a clean one), and the hits aggregated by (path, kind, value) with a count and one context.
Kinds: `number` (a 6-digit number inside the block), `range` (a written range that overlaps the block with both ends
outside it), `offset` (a seed offset up to 20,000 below the block's end), `path` (a path name holding a block number).
"""
import argparse
import gzip
import json
import os
import re
import socket
import sys
import zlib

TEXT_EXT = (".json", ".jsonl", ".csv", ".tsv", ".txt", ".log", ".md", ".py", ".out", ".toml", ".yaml", ".yml",
            ".service", ".timer", ".sh", ".cfg", ".ini", ".html", ".rs", ".lua")
# a 6-digit number not inside a longer token or a decimal fraction
NUM = re.compile(rb"(?<![0-9A-Za-z.])(9[0-9]{5})(?![0-9A-Za-z])")
RANGE = re.compile(rb"(?<![0-9A-Za-z.])(9[0-9]{5})\s*(?:-|\xe2\x80\x93|to|,|\.\.)\s*(9[0-9]{5})(?![0-9A-Za-z])")
OFFSET = re.compile(rb"seed[_-]offset[\"']?\s*[:=]?\s*(9[0-9]{5})(?![0-9])")
PATHNUM = re.compile(r"(?<![0-9])(9[0-9]{5})(?![0-9])")
OFFSET_REACH = 20000
CHUNK = 1 << 24


def wanted(path):
    p = path.lower()
    if p.endswith(".gz"):
        p = p[:-3]
        return p.endswith(TEXT_EXT) or "." not in os.path.basename(p)
    return p.endswith(TEXT_EXT)


def blocks(path):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rb") as f:
        tail = b""
        while True:
            b = f.read(CHUNK)
            if not b:
                if tail:
                    yield tail
                return
            buf = tail + b
            cut = buf.rfind(b"\n")
            if cut < 0:
                tail = buf
                continue
            yield buf[:cut + 1]
            tail = buf[cut + 1:]


def ctx(buf, m, after=60):
    return buf[max(0, m.start() - 80):m.end() + after].decode("utf-8", "replace")


def scan_buf(buf, lo, hi, add, path=""):
    """Every number, range and offset hit in one bytes buffer; add(path, kind, value, context_thunk)."""
    if b"9" not in buf:
        return
    for m in NUM.finditer(buf):
        v = int(m.group(1))
        if lo <= v <= hi:
            add(path, "number", str(v), lambda m=m: ctx(buf, m))
    for m in RANGE.finditer(buf):
        a, b = int(m.group(1)), int(m.group(2))
        if a < b and a <= hi and b >= lo and not (lo <= a <= hi or lo <= b <= hi):
            add(path, "range", f"{a}-{b}", lambda m=m: ctx(buf, m))
    for m in OFFSET.finditer(buf):
        v = int(m.group(1))
        if lo - OFFSET_REACH <= v <= hi:
            add(path, "offset", str(v), lambda m=m: ctx(buf, m, 240))


def scan_file(path, lo, hi, add):
    n = 0
    for buf in blocks(path):
        n += len(buf)
        scan_buf(buf, lo, hi, add, path)
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lo", type=int, required=True)
    ap.add_argument("--hi", type=int, required=True)
    ap.add_argument("--files-from", default=None, help="a file of NUL-separated paths to scan as well")
    ap.add_argument("roots", nargs="*")
    a = ap.parse_args()
    hits, errors, per_root = {}, [], {}

    def add(path, kind, value, context):
        k = (path, kind, value)
        if k in hits:
            hits[k]["count"] += 1
        else:
            hits[k] = {"path": path, "kind": kind, "value": value, "count": 1, "context": context()}

    def one(path, key):
        for m in PATHNUM.finditer(path):
            if a.lo <= int(m.group(1)) <= a.hi:
                add(path, "path", m.group(1), lambda: path)
        if not wanted(path) or os.path.islink(path) or not os.path.isfile(path):
            return
        try:
            n = scan_file(path, a.lo, a.hi, add)
        except (OSError, EOFError, zlib.error) as e:
            errors.append({"path": path, "error": repr(e)[:200]})
            return
        per_root[key]["files"] += 1
        per_root[key]["bytes"] += n

    for root in a.roots:
        root = os.path.expanduser(root)
        per_root[root] = {"files": 0, "bytes": 0, "exists": os.path.isdir(root)}
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if d != ".git"]
            for d in dns:
                for m in PATHNUM.finditer(d):
                    if a.lo <= int(m.group(1)) <= a.hi:
                        add(os.path.join(dp, d), "path", m.group(1), lambda: d)
            for fn in fns:
                one(os.path.join(dp, fn), root)
    if a.files_from:
        key = "files-from:" + a.files_from
        per_root[key] = {"files": 0, "bytes": 0, "exists": True}
        with open(a.files_from, "rb") as f:
            for p in f.read().split(b"\0"):
                if p:
                    one(os.fsdecode(p), key)
    json.dump({"host": socket.gethostname(), "lo": a.lo, "hi": a.hi, "roots": per_root, "errors": errors,
               "hits": sorted(hits.values(), key=lambda h: (h["path"], h["kind"], h["value"]))}, sys.stdout, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
