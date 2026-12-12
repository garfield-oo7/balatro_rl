"""Inventory the 13 Dec migration. Print explicit lists and hashes, never copy or remove files."""

import hashlib
import os
import subprocess
import sys
import unicodedata
from pathlib import Path

PROJECT = Path("personal_projects/balatro_rl")
ARCHIVE = PROJECT / "archive/from_linux_2026-12-13"
BACKUP = Path("balatro_backup/from_mac")
SKIP = {".git", ".venvs", ".venv", "venv", ".balatro", "site-packages",
        "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "buildvenv"}


def checked(name):
    path = Path(name)
    if (path.is_absolute() or ".." in path.parts or str(path) != name
            or any(c in name for c in "\t\r\n\\") or name.startswith(("#", ";"))):
        raise ValueError(repr(name))
    return path


def walk(root, skip=()):
    def fail(error):
        raise error

    for base, dirs, files in os.walk(root, onerror=fail):
        base = Path(base)
        if "pyvenv.cfg" in files:
            dirs.clear()
            continue
        for name in dirs[:]:
            path = base / name
            if name in SKIP or path in skip or path.is_symlink():
                dirs.remove(name)
                if path not in skip and name not in SKIP and path.is_symlink():
                    yield path
        for name in files:
            if name not in SKIP and not name.endswith(".pyc"):
                yield base / name


def worktree_files():
    roots = subprocess.check_output(
        ["git", "-C", PROJECT, "worktree", "list", "--porcelain"], text=True)
    for line in roots.splitlines():
        if not line.startswith("worktree "):
            continue
        absolute = Path(line[9:])
        if not absolute.is_relative_to(Path.home()):
            continue
        root = absolute.relative_to(Path.home())
        names = subprocess.check_output(["git", "-C", root, "ls-files", "--others", "-z"])
        for raw in names.split(b"\0"):
            if not raw:
                continue
            name = raw.decode()
            path = root / name
            if (set(path.parts) & SKIP or name.endswith(".pyc")
                    or name.startswith(("native/target/", "native/third_party/",
                                        "notes/decisions/move_to_mac/"))):
                continue
            if name.endswith("/"):
                if "/test_G5_" in name and name.endswith("/checkout/"):
                    yield from walk(path)
                elif "worktree " + str(path.absolute()) + "\n" not in roots:
                    raise ValueError(path)
            else:
                yield path
    for name in ("balatro_backup/linux_worktree_ignored", "balatro_backup/shop26c_c2o_linux",
                 ".cache/jru_score_api/runs", ".cache/jru_score_api/oracle",
                 ".cache/jru_score_api/oracle612", ".cache/jdrust/bench"):
        yield from walk(Path(name))
    for root in Path(".cache/jdrust").glob("wheel*"):
        yield from walk(root)
    for root in (Path(".cache/fix1-tmp"), Path(".cache/v3build-tmp")):
        yield from walk(root, {root / "torchinductor_lostcase"})


def inventory(paths):
    seen = {}
    for path in sorted(paths):
        name = str(checked(str(path)))
        if path.suffix == ".bundle":
            print("hold", name, sep="\t", file=sys.stderr)
            continue
        key = unicodedata.normalize("NFD", name).casefold()
        if key in seen:
            raise ValueError((seen[key], name))
        seen[key] = name
        if path.is_symlink():
            print("link", name, os.readlink(path), sep="\t", file=sys.stderr)
        elif not path.is_file() or path.name in {"pyvenv.cfg", ".env", "settings.local.json"}:
            raise ValueError(path)
        else:
            print(name)


def check_parents(path):
    for parent in path.parents:
        if parent.is_symlink():
            raise ValueError(f"link in path: {parent}")


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(path)
    check_parents(path)
    sha = hashlib.sha256()
    with path.open("rb") as src:
        while chunk := src.read(1024 * 1024):
            sha.update(chunk)
    return sha.hexdigest()


def hashes(root):
    for line in sys.stdin:
        path = checked(line.rstrip("\n"))
        file = root / path
        print(path, file.stat().st_size, digest(file), sep="\t")


def locate():
    """On the Mac, match Linux's from_mac payload by content, even after a rename."""
    wanted = {}
    for line in sys.stdin:
        _, size, sha = line.rstrip("\n").split("\t")
        wanted.setdefault(int(size), set()).add(sha)
    for root in (PROJECT / "archive", PROJECT / "runs", Path("balatro_backup/from_linux"),
                 Path("jru"), PROJECT / "jobs", PROJECT / ".venvs/wheels"):
        if not root.is_dir() or root.is_symlink():
            continue
        for path in walk(root, {PROJECT / "jobs/v3", ARCHIVE}):
            if path.is_symlink() or not path.is_file():
                continue
            group = wanted.get(path.stat().st_size)
            if group:
                sha = digest(path)
                if sha in group:
                    group.remove(sha)
                    print(sha, path, sep="\t")


if __name__ == "__main__":
    os.chdir(Path.home())
    mode = sys.argv[1]
    if mode == "inventory":
        inventory(worktree_files())
    elif mode == "backup":
        inventory(walk(BACKUP))
    elif mode == "preflight":
        for line in sys.stdin:
            target = ARCHIVE / checked(line.rstrip("\n"))
            check_parents(target)
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise ValueError(target)
    elif mode == "locate":
        locate()
    elif mode in ("source", "arrival"):
        hashes(ARCHIVE if mode == "arrival" else Path("."))
    else:
        raise SystemExit("inventory | backup | preflight | source | arrival | locate")
