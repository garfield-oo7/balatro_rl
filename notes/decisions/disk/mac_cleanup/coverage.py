"""Per-file coverage check for removal candidates on the Mac (read-only).

    nice -n 19 python3 -I coverage.py HOME OUT_DIR CANDIDATE...

For every regular file under each CANDIDATE folder it decides where another copy lives:
  git       tracked by the folder's own repository at a HEAD that is on origin, and unmodified
  gitmeta   inside a `.git` folder of a job copy whose HEAD is on origin and that has no unpushed commits
  cache     rebuildable: __pycache__, .pytest_cache, *.pyc, venv/.venvs, uvcache, target*, pyroot*
  mac       same sha256 found outside the candidates on this Mac (archive/, ~/balatro_backup, the home checkout)
  NONE      no other copy found: the file is the last copy on this Mac
For `mac` and `NONE` files it also reports whether the sha256 is in a recorded Linux copy list
(notes/decisions/disk/backup/**), i.e. a second copy on the Linux box's ~/balatro_backup.

Writes OUT_DIR/<candidate-name>.tsv.gz (path, bytes, class, sha256, copy) and prints a summary per candidate.
Index files are hashed only when their size equals the size of a candidate file that needs a copy.
"""
from __future__ import annotations

import gzip
import hashlib
import os
import re
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

CACHE_PARTS = {"__pycache__", ".pytest_cache", "venv", ".venv", ".venvs", "uvcache", ".ruff_cache", ".mypy_cache"}
CACHE_PREFIX = ("target", "pyroot")
HEX64 = re.compile(r"\b[0-9a-f]{64}\b")


def sha256(p: str) -> str:
    d = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            d.update(b)
    return d.hexdigest()


def walk(root: Path, skip: set[Path]):
    for dp, dn, fn in os.walk(root):
        dpp = Path(dp)
        dn[:] = [d for d in dn if (dpp / d) not in skip]
        for n in fn:
            p = dpp / n
            if p.is_symlink() or not p.is_file():
                continue
            yield p


def is_cache(rel: Path) -> bool:
    if rel.suffix == ".pyc":
        return True
    return any(part in CACHE_PARTS or part.startswith(CACHE_PREFIX) for part in rel.parts[:-1])


def repo_info(top: Path):
    """Repos under a candidate: {repo_root: (head_on_origin and no unpushed, set of clean tracked rel paths)}."""
    out = {}
    for g in sorted(top.rglob(".git")):
        if not g.is_dir():
            continue
        r = g.parent
        run = lambda *a: subprocess.run(["git", "-C", str(r), *a], capture_output=True, text=True)
        head = run("rev-parse", "HEAD").stdout.strip()
        on_origin = bool(run("branch", "-r", "--contains", head).stdout.strip())
        unpushed = run("rev-list", "--count", "--branches", "--not", "--remotes").stdout.strip()
        ok = on_origin and unpushed == "0" and not run("stash", "list").stdout.strip()
        tracked = set(run("ls-files", "-z").stdout.split("\0")) - {""}
        modified = set(run("diff", "--name-only", "-z", "HEAD").stdout.split("\0")) - {""}
        out[r] = (ok, tracked - modified)
    return out


def linux_listed(home: Path) -> set[str]:
    base = home / "notes/decisions/disk/backup"
    hs: set[str] = set()
    for p in base.rglob("*"):
        if not p.is_file():
            continue
        # Lists that describe copies held on Linux: hashes of Linux files, copies sent to Linux, Linux archives.
        name = p.name
        if not any(k in name for k in ("linux_hashes", "mac_only", "raw_mac_only", "from_mac", "linux_archive")):
            continue
        opener = gzip.open if name.endswith(".gz") else open
        with opener(p, "rt") as f:
            for line in f:
                m = HEX64.search(line)
                if m:
                    hs.add(m.group(0))
    return hs


def main():
    home = Path(sys.argv[1]).resolve()
    out_dir = Path(sys.argv[2])
    cands = [Path(c).resolve() for c in sys.argv[3:]]
    out_dir.mkdir(parents=True, exist_ok=True)
    skip = set(cands)

    # 1. classify candidate files
    rows = {}  # cand -> list of [rel, bytes, class, sha, copy]
    need_hash: list[str] = []
    for c in cands:
        repos = repo_info(c)
        lst = []
        for p in walk(c, set()):
            rel = p.relative_to(c)
            size = p.stat().st_size
            cls = None
            for r, (ok, tracked) in sorted(repos.items(), key=lambda kv: -len(kv[0].parts)):  # deepest repo first
                if p.is_relative_to(r):
                    rr = p.relative_to(r)
                    if rr.parts[0] == ".git":
                        cls = "gitmeta" if ok else None
                    elif ok and str(rr) in tracked:
                        cls = "git"
                    break
            if cls is None and is_cache(rel):
                cls = "cache"
            if cls is None:
                need_hash.append(str(p))
            lst.append([p, size, cls])
        rows[c] = lst

    with ProcessPoolExecutor(3) as ex:
        hashed = dict(zip(need_hash, ex.map(sha256, need_hash, chunksize=8)))
    need_sizes = {os.path.getsize(p) for p in need_hash}

    # 2. index of other copies on this Mac (size-filtered)
    idx_roots = [home / "archive", Path.home() / "balatro_backup", home]
    idx_skip = skip | {home / "jobs", home / ".git", home / ".venvs", home / "archive"}
    cand_files = []
    seen = set()
    for root in idx_roots:
        s = idx_skip - {root}
        for p in walk(root, s):
            if p in seen:
                continue
            seen.add(p)
            try:
                if p.stat().st_size in need_sizes:
                    cand_files.append(str(p))
            except OSError:
                pass
    with ProcessPoolExecutor(3) as ex:
        idx = defaultdict(list)
        for p, h in zip(cand_files, ex.map(sha256, cand_files, chunksize=8)):
            idx[h].append(p)

    linux = linux_listed(home)

    # 3. write
    for c, lst in rows.items():
        summ = defaultdict(lambda: [0, 0])
        none_linux = [0, 0]
        with gzip.open(out_dir / f"{c.parent.name}_{c.name}.tsv.gz", "wt") as f:
            f.write("path\tbytes\tclass\tsha256\tcopy\tlinux_listed\n")
            for p, size, cls in lst:
                h, copy, ll = "", "", ""
                if cls is None:
                    h = hashed[str(p)]
                    others = idx.get(h, [])
                    cls = "mac" if others else "NONE"
                    copy = others[0] if others else ""
                    ll = "1" if h in linux else "0"
                    if cls == "NONE" and ll == "1":
                        none_linux[0] += 1
                        none_linux[1] += size
                summ[cls][0] += 1
                summ[cls][1] += size
                f.write(f"{p}\t{size}\t{cls}\t{h}\t{copy}\t{ll}\n")
        parts = ", ".join(f"{k} {v[0]} files {v[1]/1e9:.3f} GB" for k, v in sorted(summ.items()))
        print(f"{c}: {parts}; NONE but on a Linux list: {none_linux[0]} files {none_linux[1]/1e9:.3f} GB", flush=True)


if __name__ == "__main__":
    main()
