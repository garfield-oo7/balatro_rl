"""Compress a finished panel's raw output in place (disk review, 17 Nov 2026).

A panel (`rust_shop_panel.py --out OUT`) leaves two full copies of its games: the resume record OUT/ckpt/*.jsonl and
the merged OUT/results.json. Both are kept as the raw record, but compressed: JSON text shrinks about 30-45 times.
Run this at close-out, after the panel finished and was recorded, never while it runs (the JSONL is its resume record).

    .venvs/py-rust023/bin/python scripts/finalize_panel.py OUT [OUT ...]

For each OUT it checks that results.json covers every job's deals once each (offset..offset+n-1), then writes
results.json.gz and ckpt/<job>.jsonl.gz (gzip level 9, mtime 0, so the same input gives the same bytes), reads each
back and checks the sha256 of the decompressed bytes, records the original sha256 and size in OUT/finalized.json, and
only then removes the uncompressed file. `rust_shop_panel.py --record-from` reads results.json.gz too.
Read the files back with raw_files.read_bytes (either form).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from raw_files import gzip_verified, read_bytes  # noqa: E402


def check_complete(data: dict, label: str) -> None:
    """Every job in results.json plays deals offset..offset+n-1 once each."""
    lo, n = data.get("seed_offset"), data.get("n")
    if not isinstance(lo, int) or not isinstance(n, int) or not data.get("results"):
        raise SystemExit(f"{label}: no seed_offset, n or results")
    want = list(range(lo, lo + n))
    for r in data["results"]:
        if sorted(int(x["seed"]) for x in r["rows"]) != want:
            raise SystemExit(f"{label}: {r.get('agent')} {r.get('arm')} does not cover deals {lo}..{lo + n - 1} once each")


def fsync_dir(d: Path) -> None:
    """Make a folder's entries (a rename, a new or removed file) durable across a machine crash."""
    import os
    fd = os.open(d, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_record(out: Path, record: dict) -> None:
    """finalized.json through a temporary file, flushed to disk and renamed over the old one, so an interruption
    leaves the previous complete record, never a torn one."""
    import os
    tmp = out / "finalized.json.tmp"
    with open(tmp, "w") as f:
        f.write(json.dumps(record, indent=1, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, out / "finalized.json")
    fsync_dir(out)


def finalize(out: Path) -> dict:
    """Idempotent: a rerun after an interruption, or on a finished folder, completes the same work."""
    import os
    res = out / "results.json"
    if not res.exists() and not (out / "results.json.gz").exists():
        raise SystemExit(f"{out}: no results.json or results.json.gz (the panel did not finish)")
    check_complete(json.loads(read_bytes(res)), str(res))
    record = json.loads((out / "finalized.json").read_text()) if (out / "finalized.json").exists() else {}
    for f in [res] + sorted((out / "ckpt").glob("*.jsonl")):
        if not f.exists():
            continue
        info = gzip_verified(f)
        gz = f.with_name(f.name + ".gz")
        with open(gz, "rb") as fh:                     # the compressed copy and its record are on disk
            os.fsync(fh.fileno())                      # (contents and folder entries) before the original goes
        fsync_dir(gz.parent)
        record[str(f.relative_to(out))] = info
        write_record(out, record)
        f.unlink()
        fsync_dir(f.parent)
    return record


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("out", nargs="+", type=Path, help="panel --out folders")
    for out in p.parse_args().out:
        rec = finalize(out)
        raw = sum(v["bytes"] for v in rec.values())
        gz = sum(v["gz_bytes"] for v in rec.values())
        print(f"{out}: {len(rec)} files, {raw / 1e6:.1f} MB -> {gz / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
