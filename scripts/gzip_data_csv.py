"""Store the per-game CSVs of data/**/shop_baseline/<cell>/ gzipped (notes/decisions/data_csv_gz/plan.md).

    .venvs/py-rust023/bin/python scripts/gzip_data_csv.py inventory   # write the inventory (before any change)
    .venvs/py-rust023/bin/python scripts/gzip_data_csv.py convert [--git]
    .venvs/py-rust023/bin/python scripts/gzip_data_csv.py verify      # every inventoried file, by git blob id
    .venvs/py-rust023/bin/python scripts/gzip_data_csv.py check       # the tree rule (minimum tests, step 7)
    .venvs/py-rust023/bin/python scripts/gzip_data_csv.py rollback    # undo an uncommitted conversion
    .venvs/py-rust023/bin/python scripts/gzip_data_csv.py audit       # reader/writer lines the guard test checks

inventory: every tracked plain `*.csv` under data/**/shop_baseline/<cell>/ (not `._*`) with its HEAD git blob id,
size and sha256, written atomically to INVENTORY with the base commit. Refused when a file differs from its HEAD blob
or its `.csv.gz` already exists. convert: per inventoried file, a verified gzip (raw_files.gzip_verified), then the
plain file is removed; `--git` stages exactly those pairs (never `git add -A`). A rerun resumes from the inventory.
verify: each inventoried path exists only as `.csv.gz` and its decompressed bytes have the inventoried git blob id
(a proof that does not use the conversion code), then `check`. check: no plain CSV, no plain/gz pair, no leftover
`.*.tmp` under any shop_baseline cell. rollback: refuses unless every surviving plain file and every gzip still matches
the inventory, then writes the plain files back and removes the gzips. Exit 1 on any failure.
"""
from __future__ import annotations

import argparse
import ast
import gzip
import hashlib
import io
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import raw_files  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "notes" / "decisions" / "data_csv_gz"
INVENTORY = NOTES / "inventory.tsv.gz"
ALLOWLIST = NOTES / "reader_audit.tsv"
FROZEN = NOTES / "frozen.tsv"
COLUMNS = ("path", "blob", "bytes", "sha256")


def git(*args: str, root: Path = ROOT, stdin: str | None = None) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True,
                          input=stdin).stdout


def blob_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def blob_id_gz(gz_path: Path, expected_bytes: int | str | None) -> str | None:
    """Hash the decompressed Git blob, returning None for a wrong inventory length."""
    try:
        size = int(expected_bytes)
    except (TypeError, ValueError):  # No usable length for the Git header.
        return blob_id(gzip.decompress(gz_path.read_bytes()))
    digest = hashlib.sha1(b"blob %d\0" % size)
    total = 0
    with gzip.open(gz_path, "rb") as stream:
        while chunk := stream.read(raw_files.CHUNK):
            digest.update(chunk)
            total += len(chunk)
    return digest.hexdigest() if total == size else None


def in_cell(rel: str) -> bool:
    """data/**/shop_baseline/<cell>/<file>: the folder rule."""
    parts = rel.split("/")
    return parts[0] == "data" and len(parts) >= 4 and parts[-3] == "shop_baseline"


def tracked_plain(root: Path) -> dict[str, str]:
    """{path: HEAD blob id} of the tracked plain CSVs in shop_baseline cells."""
    out = {}
    for line in git("ls-tree", "-r", "HEAD", "--", "data", root=root).splitlines():
        meta, rel = line.split("\t", 1)
        name = rel.rsplit("/", 1)[-1]
        if in_cell(rel) and name.endswith(".csv") and not name.startswith("._"):
            out[rel] = meta.split()[2]
    return out


def read_inventory(path: Path = INVENTORY) -> tuple[str, list[dict]]:
    lines = gzip.decompress(path.read_bytes()).decode().splitlines()
    base = lines[0].removeprefix("# base ")
    if lines[1].split("\t") != list(COLUMNS):
        raise ValueError(f"{path}: bad header")
    return base, [dict(zip(COLUMNS, x.split("\t"))) for x in lines[2:]]


def cmd_inventory(root: Path, inv: Path) -> int:
    if inv.exists():
        print(f"{inv} exists; convert resumes from it (remove it only after a full rollback). A later pass writes its "
              f"own inventory: --inventory notes/decisions/<experiment>/csv_gz_inventory.tsv.gz")
        return 1
    rows, bad = [], []
    for rel, blob in sorted(tracked_plain(root).items()):
        p = root / rel
        if p.with_name(p.name + ".gz").exists():
            bad.append(f"{rel}: {p.name}.gz already exists")
            continue
        data = p.read_bytes() if p.exists() else None
        if data is None or blob_id(data) != blob:
            bad.append(f"{rel}: {'missing' if data is None else 'differs from its HEAD blob'}")
            continue
        rows.append((rel, blob, str(len(data)), hashlib.sha256(data).hexdigest()))
    if bad:
        print("REFUSED\n" + "\n".join(bad[:50]))
        return 1
    text = f"# base {git('rev-parse', 'HEAD', root=root).strip()}\n" + "\t".join(COLUMNS) + "\n" + \
        "".join("\t".join(r) + "\n" for r in rows)
    inv.parent.mkdir(parents=True, exist_ok=True)
    tmp = inv.with_name(f".{inv.name}.tmp")
    tmp.write_bytes(gzip.compress(text.encode(), mtime=0))
    os.replace(tmp, inv)
    print(f"inventory: {len(rows)} files, {sum(int(r[2]) for r in rows):,} bytes -> {inv}")
    return 0


def cmd_convert(root: Path, inv: Path, stage: bool) -> int:
    base, rows = read_inventory(inv)
    if (head := git("rev-parse", "HEAD", root=root).strip()) != base:
        print(f"REFUSED: HEAD {head} is not the inventory's base {base}")
        return 1
    plain_bytes = gz_bytes = 0
    for i, r in enumerate(rows):
        p = root / r["path"]
        gz = p.with_name(p.name + ".gz")
        if p.exists():
            if blob_id(p.read_bytes()) != r["blob"]:
                print(f"REFUSED: {r['path']} changed since the inventory")
                return 1
            got = raw_files.gzip_verified(p)              # read-back sha256 checked inside
            if got["sha256"] != r["sha256"]:
                print(f"REFUSED: {r['path']} sha256 {got['sha256']} != inventory")
                return 1
            p.unlink()
        elif not gz.exists() or blob_id(gzip.decompress(gz.read_bytes())) != r["blob"]:
            print(f"REFUSED: {r['path']}: plain file gone and no matching gzip")
            return 1
        plain_bytes += int(r["bytes"])
        gz_bytes += gz.stat().st_size
        if (i + 1) % 500 == 0:
            print(f"  {i + 1}/{len(rows)}", flush=True)
    if stage:
        git("rm", "--cached", "-q", "--pathspec-from-file=-", root=root, stdin="\n".join(r["path"] for r in rows))
        git("add", "--pathspec-from-file=-", root=root, stdin="\n".join(r["path"] + ".gz" for r in rows))
    print(f"converted {len(rows)} files: {plain_bytes:,} -> {gz_bytes:,} bytes{' (staged)' if stage else ''}")
    return 0


def tree_problems(root: Path) -> list[str]:
    bad = []
    for sb in sorted((root / "data").rglob("shop_baseline")):
        for cell in sorted(x for x in sb.iterdir() if x.is_dir()):
            names = {p.name for p in cell.iterdir()}
            for n in sorted(names):
                if n.startswith("._"):
                    continue
                if n.endswith(".csv"):
                    bad.append(f"{cell.relative_to(root)}/{n}: plain CSV"
                               + (" beside its .gz" if n + ".gz" in names else ""))
                elif n.startswith(".") and n.endswith(".tmp"):
                    bad.append(f"{cell.relative_to(root)}/{n}: leftover temp file")
    return bad


def cmd_check(root: Path) -> int:
    bad = tree_problems(root)
    print("\n".join(bad[:50]) + (f"\n... {len(bad)} in all" if len(bad) > 50 else "") if bad else
          "check: every shop_baseline CSV is gzipped, no pairs, no temp files")
    return 1 if bad else 0


def cmd_verify(root: Path, inv: Path) -> int:
    _, rows = read_inventory(inv)
    bad = []
    for r in rows:
        p = root / r["path"]
        gz = p.with_name(p.name + ".gz")
        if p.exists():
            bad.append(f"{r['path']}: plain file still present")
        elif not gz.exists():
            bad.append(f"{r['path']}.gz: missing")
        elif (actual := blob_id_gz(gz, r.get("bytes"))) is None:
            bad.append(f"{r['path']}.gz: decompressed size differs from inventory")
        elif actual != r["blob"]:
            bad.append(f"{r['path']}.gz: decompressed blob id != inventory {r['blob']}")
    print("\n".join(bad[:50]) if bad else f"verify: {len(rows)} files decompress to their inventoried git blob ids")
    return 1 if bad or cmd_check(root) else 0


def cmd_rollback(root: Path, inv: Path) -> int:
    _, rows = read_inventory(inv)
    plan, bad = [], []
    for r in rows:                                       # pass 1: check everything, touch nothing
        p = root / r["path"]
        gz = p.with_name(p.name + ".gz")
        if p.exists() and blob_id(p.read_bytes()) != r["blob"]:
            bad.append(f"{r['path']}: plain file differs from the inventory (a local edit?)")
        if gz.exists():
            actual = blob_id_gz(gz, r.get("bytes"))
            if actual is None:
                bad.append(f"{r['path']}.gz: decompressed size differs from inventory")
            elif actual != r["blob"]:
                bad.append(f"{r['path']}.gz: not this conversion's output")
        if not p.exists() and not gz.exists():
            bad.append(f"{r['path']}: neither form exists")
        plan.append((p, gz))
    if bad:
        print("REFUSED\n" + "\n".join(bad[:50]))
        return 1
    for p, gz in plan:                                   # pass 2
        if gz.exists():
            if not p.exists():
                p.write_bytes(gzip.decompress(gz.read_bytes()))
            gz.unlink()
    paths = [str(x.relative_to(root)) for pair in plan for x in pair]
    git("reset", "-q", "--pathspec-from-file=-", root=root, stdin="\n".join(paths))   # unstage a `convert --git`
    print(f"rolled back {len(plan)} files (working tree and index); the inventory {inv} can now be removed")
    return 0


# ------------------------------------------------------------------------------------------------ audit (guard)
STREAMS = ("visits runs events hand_events hands game_end blinds af_sales af_changes ao_firings lh_decisions oh_log "
           "oh_owner rr_track rr_log offers swaps rao_track rao_log rb_log rb_track b1_log b1_track s26_exits ao2_log "
           "k_log fill aov_redemptions aov_offers c_acq c_sales c_removed c_entries c_shop c_opp c_visits c_packs").split()
STREAM_RE = re.compile(r"(?<![\w.])(?:" + "|".join(STREAMS) + r")\.csv(?![\w.])")
PATTERN_RE = re.compile(r"\*\.csv|^\.csv$")
MAX_STREAM_LEN = max(len(s) for s in STREAMS)
WORD_END = re.compile(r"[a-z0-9_]+\Z")
SPLIT_OR_ESCAPE = re.compile(r"""\\[0-7xNuU\r\n]|\.cs?['"{]|['"{]c(?:s|['"{])""")
EXEMPT_RE = re.compile(r"raw_files|\b(?:open_text|content_sha256|csv_files|csv_tree|write_csv_gz)\(|\brf\.(?:read_bytes|exists)\(")
BARE_RE = re.compile(r"(?<!rf\.)(?<!raw_files\.)\b(?:exists|is_file|isfile|glob|rglob|stat)\(|(?<![\w.])open\(")


def exempt(line: str) -> bool:
    """A line that reads through raw_files, with no bare existence check, glob or open beside it."""
    return bool(EXEMPT_RE.search(line)) and not BARE_RE.search(line)
SCAN_SUFFIXES = (".py", ".sh", ".patch")


def _candidate(path: Path, text: str) -> bool:
    """Every match needs .csv, either verbatim or assembled in a Python string."""
    if path.suffix != ".py":
        return ".csv" in text
    # Escapes can supply characters or join lines. A split after .c or .cs ends
    # at a quote or debug f-string brace. A split after . starts the next
    # fragment with c, followed by s or another split. Allow all of these.
    if SPLIT_OR_ESCAPE.search(text):
        return True
    for match in re.finditer(r"\.csv", text):
        end = match.start()
        word = WORD_END.search(text, max(0, end - MAX_STREAM_LEN), end)
        # An intact suffix can stand alone, follow *, or follow the last
        # fragment of a stream name. A preceding escape can extend the word.
        if not word or any(s.endswith(word[0]) or word[0].endswith(s) for s in STREAMS):
            return True
    return False


def _literal_lines(path: Path, text: str) -> set[int]:
    """Lines holding a string literal (not a docstring) that names a stream CSV or a `*.csv`/`.csv` pattern."""
    hit = lambda s: STREAM_RE.search(s) or PATTERN_RE.search(s)  # noqa: E731
    if path.suffix != ".py":
        return {i for i, line in enumerate(text.splitlines(), 1) if not line.lstrip().startswith("#") and hit(line)}
    stack = [ast.parse(text)]
    docs = set()
    src, out = text.splitlines(), set()
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body:
            if isinstance(n.body[0], ast.Expr):
                docs.add(n.body[0].value)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n not in docs and hit(n.value):
            span = range(n.lineno, (n.end_lineno or n.lineno) + 1)
            out.update([i for i in span if hit(src[i - 1])] or [n.lineno])
        stack.extend(ast.iter_child_nodes(n))
    return out


GUARD_FILES = ("scripts/raw_files.py", "scripts/gzip_data_csv.py", "tests/test_data_csv_gz.py",
               "notes/decisions/data_csv_gz/trial/")      # the guard itself and its trial tooling


def scan_files(root: Path) -> list[str]:
    tracked = git("ls-files", "scripts", "tests", "notes", "logs", root=root).split()
    return [f for f in tracked if f.endswith(SCAN_SUFFIXES) and not f.startswith(GUARD_FILES)]


def frozen(root: Path) -> dict[str, str]:
    f = root / FROZEN.relative_to(ROOT)
    if not f.exists():
        return {}
    rows = [x.split("\t") for x in f.read_text().splitlines()[1:] if x]
    return {path: blob for path, blob, *_ in rows}


def audit(root: Path = ROOT) -> list[tuple[str, str]]:
    """(file, stripped line) of every unexempted candidate line, frozen files (unchanged blob) skipped."""
    froz = frozen(root)
    out = []
    for rel in scan_files(root):
        p = root / rel
        data = p.read_bytes()
        if rel in froz and froz[rel] == blob_id(data):
            continue
        text = data.decode(errors="replace")
        if rel.startswith(("notes/", "logs/")) and rel not in froz:
            if ".csv" not in text or not STREAM_RE.search(text):
                continue
        if not _candidate(p, text):
            continue
        lines = text.splitlines()
        try:
            hits = _literal_lines(p, text)
        except SyntaxError:
            hits = {i for i, line in enumerate(lines, 1) if STREAM_RE.search(line) or PATTERN_RE.search(line)}
        out += [(rel, lines[i - 1].strip()) for i in sorted(hits) if not exempt(lines[i - 1])]
    return out


def allowlist(root: Path = ROOT) -> dict[tuple[str, str], str]:
    f = root / ALLOWLIST.relative_to(ROOT)
    rows = [x.split("\t") for x in f.read_text().splitlines()[1:] if x] if f.exists() else []
    return {(a, b): c for a, b, c in rows}


def cmd_audit(root: Path) -> int:
    allowed = allowlist(root)
    new = [x for x in audit(root) if x not in allowed]
    for f, line in new:
        print(f"{f}\t{line}")
    print(f"audit: {len(new)} unaudited lines", file=sys.stderr)
    return 1 if new else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("inventory", "convert", "verify", "check", "rollback", "audit"))
    ap.add_argument("--git", action="store_true", help="convert: stage exactly the converted pairs")
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--inventory", type=Path, default=None)
    a = ap.parse_args(argv)
    inv = a.inventory or a.root / INVENTORY.relative_to(ROOT)
    return {"inventory": lambda: cmd_inventory(a.root, inv), "convert": lambda: cmd_convert(a.root, inv, a.git),
            "verify": lambda: cmd_verify(a.root, inv), "check": lambda: cmd_check(a.root),
            "rollback": lambda: cmd_rollback(a.root, inv), "audit": lambda: cmd_audit(a.root)}[a.cmd]()


if __name__ == "__main__":
    sys.exit(main())
