"""Raw output files that may be gzipped (disk review, 17 Nov 2026).

read_bytes(path): the bytes of `path`, or of `path`.gz when only the compressed file exists (or `path` ends in .gz).
gzip_verified(path): write `path`.gz deterministically (level 9, mtime 0, no file name), read it back, check the
decompressed sha256 equals the original's; returns {"sha256", "bytes", "gz_sha256", "gz_bytes"}. An existing `path`.gz
(a run stopped before removing `path`) is reused only if it reads back to the same bytes. It never removes `path`;
the caller does that after recording the result.

Per-game CSVs (data_csv_gz, 24 Nov 2026): every CSV in a data/**/shop_baseline/<cell>/ folder is stored as
`<name>.csv.gz`. Readers name the logical `<name>.csv` and go through these, which accept either form:
open_text(path, **kw): a text handle, the same as open(path, **kw) on the plain file.
content_sha256(path): sha256 of the decompressed bytes, so a hash pinned on the plain file still matches.
exists(path): `path` or `path.gz` exists.
csv_files(folder): the logical `<name>.csv` paths of the CSVs in `folder`, in either form, sorted; csv_tree(root) the
same for every folder under `root`.
write_csv_gz(path, rows, columns): the bytes the old plain writer produced, gzipped (level 9, mtime 0, no name),
written through a temp file; an earlier file in either form is removed before anything is written, so a failure
leaves the file missing (loud), never stale or mixed with older streams.
A CSV present in both forms is refused (FileExistsError): one of them is stale.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import os
import shutil
from collections import Counter
from pathlib import Path

CHUNK = 1 << 20


def _sha(fh) -> tuple[str, int]:
    h, n = hashlib.sha256(), 0
    for b in iter(lambda: fh.read(CHUNK), b""):
        h.update(b)
        n += len(b)
    return h.hexdigest(), n


def resolve(path) -> Path:
    p = Path(path)
    if p.suffix != ".gz" and not p.exists() and p.with_name(p.name + ".gz").exists():
        return p.with_name(p.name + ".gz")
    return p


def _resolve_csv(path) -> Path:
    """resolve(), refusing a CSV present both plain and gzipped."""
    p = Path(path)
    plain = p.with_name(p.name[:-3]) if p.name.endswith(".csv.gz") else p
    if plain.name.endswith(".csv") and plain.exists() and plain.with_name(plain.name + ".gz").exists():
        raise FileExistsError(f"{plain} exists both plain and gzipped; one of them is stale")
    return resolve(p)


def read_bytes(path) -> bytes:
    p = _resolve_csv(path)
    return gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()


def open_text(path, **kw):
    p = _resolve_csv(path)
    return gzip.open(p, "rt", **kw) if p.suffix == ".gz" else open(p, **kw)


def exists(path) -> bool:
    """`path` exists in either form (a plain/gz pair is refused)."""
    return _resolve_csv(path).exists()


def content_sha256(path) -> str:
    p = _resolve_csv(path)
    with (gzip.open(p, "rb") if p.suffix == ".gz" else open(p, "rb")) as fh:
        return _sha(fh)[0]


def csv_files(folder) -> list[Path]:
    folder = Path(folder)
    names = sorted(p.name[:-3] if p.name.endswith(".gz") else p.name
                   for p in folder.iterdir() if p.name.endswith((".csv", ".csv.gz")) and not p.name.startswith("._"))
    if twins := [n for n, count in Counter(names).items() if count > 1]:
        raise FileExistsError(f"{folder}: {twins} exist both plain and gzipped; one of each is stale")
    return [folder / n for n in names]


def csv_tree(root) -> list[Path]:
    """csv_files of every folder under `root` (recursive), sorted."""
    root = Path(root)
    return sorted(q for d in sorted({p.parent for p in root.rglob("*.csv*")}) for q in csv_files(d))


def write_csv_gz(path, rows: list[dict], columns: tuple = ()) -> None:
    dst = Path(path)
    if not dst.name.endswith(".csv.gz"):
        raise ValueError(f"{dst}: write_csv_gz writes <name>.csv.gz")
    plain = dst.with_name(dst.name[:-3])
    _resolve_csv(plain)                                # refuses an existing pair before anything is touched
    for old in (plain, dst):                           # an earlier recording, either form, is gone before anything is
        old.unlink(missing_ok=True)                    # written: any failure leaves the file missing, never stale
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(dict.fromkeys([*columns, *(k for r in rows for k in r)])) or ["seed"])
    w.writeheader()
    w.writerows(rows)
    tmp = dst.with_name(f".{dst.name}.tmp")             # matches no `<stream>.csv*` glob
    with open(tmp, "wb") as fo, gzip.GzipFile(filename="", mode="wb", fileobj=fo, compresslevel=9, mtime=0) as gz:
        gz.write(buf.getvalue().encode())
    os.replace(tmp, dst)


def gzip_verified(path) -> dict:
    src = Path(path)
    dst = src.with_name(src.name + ".gz")
    with open(src, "rb") as fi:
        sha, n = _sha(fi)
    if dst.exists():                                   # a run stopped after writing it: reuse it only if it matches
        with gzip.open(dst, "rb") as fi:
            if _sha(fi) != (sha, n):
                raise FileExistsError(f"{dst} exists and does not match {src}")
        with open(dst, "rb") as fi:
            gz_sha, gz_n = _sha(fi)
        return {"sha256": sha, "bytes": n, "gz_sha256": gz_sha, "gz_bytes": gz_n}
    tmp = dst.with_name(f".{dst.name}.tmp")             # matches no `<stream>.csv*` glob
    with open(src, "rb") as fi, open(tmp, "wb") as fo, \
            gzip.GzipFile(filename="", mode="wb", fileobj=fo, compresslevel=9, mtime=0) as gz:
        shutil.copyfileobj(fi, gz, CHUNK)
    with gzip.open(tmp, "rb") as fi:
        back, m = _sha(fi)
    if (back, m) != (sha, n):
        tmp.unlink()
        raise ValueError(f"{src}: compressed copy does not read back to the same bytes")
    os.replace(tmp, dst)
    with open(dst, "rb") as fi:
        gz_sha, gz_n = _sha(fi)
    return {"sha256": sha, "bytes": n, "gz_sha256": gz_sha, "gz_bytes": gz_n}
