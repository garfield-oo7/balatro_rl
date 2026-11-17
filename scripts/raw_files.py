"""Raw output files that may be gzipped (disk review, 17 Nov 2026).

read_bytes(path): the bytes of `path`, or of `path`.gz when only the compressed file exists (or `path` ends in .gz).
gzip_verified(path): write `path`.gz deterministically (level 9, mtime 0, no file name), read it back, check the
decompressed sha256 equals the original's; returns {"sha256", "bytes", "gz_sha256", "gz_bytes"}. An existing `path`.gz
(a run stopped before removing `path`) is reused only if it reads back to the same bytes. It never removes `path`;
the caller does that after recording the result.
"""
from __future__ import annotations

import gzip
import hashlib
import shutil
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


def read_bytes(path) -> bytes:
    p = resolve(path)
    return gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()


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
    tmp = dst.with_name(dst.name + ".tmp")
    with open(src, "rb") as fi, open(tmp, "wb") as fo, \
            gzip.GzipFile(filename="", mode="wb", fileobj=fo, compresslevel=9, mtime=0) as gz:
        shutil.copyfileobj(fi, gz, CHUNK)
    with gzip.open(tmp, "rb") as fi:
        back, m = _sha(fi)
    if (back, m) != (sha, n):
        tmp.unlink()
        raise ValueError(f"{src}: compressed copy does not read back to the same bytes")
    tmp.rename(dst)
    with open(dst, "rb") as fi:
        gz_sha, gz_n = _sha(fi)
    return {"sha256": sha, "bytes": n, "gz_sha256": gz_sha, "gz_bytes": gz_n}
