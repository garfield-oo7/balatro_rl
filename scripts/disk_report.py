"""Read-only disk report for the project (disk review, 17 Nov 2026). Changes nothing.

    python3 scripts/disk_report.py [ROOT ...]        # default: the project home

Prints, for each ROOT: the size of each top-level folder, then what usually grows: checkpoint zips under ckpt/,
uncompressed raw panel output (results.json, *.jsonl) that finalize_panel.py has not compressed yet, plain CSVs in
data/**/shop_baseline/ cells that gzip_data_csv.py has not compressed (data_csv_gz), and job copies under jobs/. Ends with the disk's free space.

Sizes are allocated bytes, as `du` counts them. On the Mac, job copies are APFS clones that share blocks with the
home until a file changes, so the sum overstates the real cost; free space is the honest measure of what removing
something would give back.
"""
from __future__ import annotations

import os
import shutil
import sys
from collections import Counter
from pathlib import Path


def walk(root: Path):
    for dp, _, fn in os.walk(root):                   # everything, build caches and .git included
        for n in fn:
            p = os.path.join(dp, n)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if not os.path.islink(p):
                yield Path(p), st.st_blocks * 512


SB_PLAIN = "plain CSVs in data/**/shop_baseline cells (gzip_data_csv.py)"


def kind(p: Path) -> str | None:
    if p.parent.name == "ckpt" and p.suffix == ".zip":
        return "checkpoint zips (ckpt/*.zip)"
    if p.name == "results.json" or p.suffix == ".jsonl" and p.parent.name == "ckpt":
        return "raw panel output not compressed (results.json, ckpt/*.jsonl)"
    if p.suffix == ".csv" and len(p.parts) > 4 and p.parts[-3] == "shop_baseline" and "data" in p.parts[:-3] \
            and not p.name.startswith("._"):                 # data/**/shop_baseline/<cell>/<name>.csv (any depth)
        return SB_PLAIN
    return None


def gb(n: int) -> str:
    return f"{n / 1e9:8.2f} GB"


def report(root: Path) -> None:
    top, kinds, count = Counter(), Counter(), Counter()
    for p, size in walk(root):
        rel = p.relative_to(root).parts
        top[rel[0] if len(rel) > 1 else "(files at the top)"] += size
        if k := kind(p):
            kinds[k] += size
            count[k] += 1
        if rel[0] == "jobs":
            kinds["job copies (jobs/)"] += size
            count["job copies (jobs/)"] += 1
    print(f"{root}  total {gb(sum(top.values()))}")
    for name, size in top.most_common(15):
        print(f"  {gb(size)}  {name}")
    print("  what usually grows:")
    for k in ("checkpoint zips (ckpt/*.zip)", "raw panel output not compressed (results.json, ckpt/*.jsonl)",
              SB_PLAIN, "job copies (jobs/)"):
        print(f"  {gb(kinds[k])}  {count[k]:6d} files  {k}")


def main() -> None:
    roots = [Path(a).expanduser().resolve() for a in sys.argv[1:]] or [Path(__file__).resolve().parents[1]]
    for r in roots:
        report(r)
    free = shutil.disk_usage(roots[0])
    print(f"disk: {gb(free.free)} free of {gb(free.total)}")


if __name__ == "__main__":
    main()
