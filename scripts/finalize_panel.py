"""Compress a finished panel's raw output in place (disk review, 17 Nov 2026).

A panel (`rust_shop_panel.py --out OUT`) leaves two full copies of its games: the resume record OUT/ckpt/*.jsonl and
the merged OUT/results.json. Both are kept as the raw record, but compressed: JSON text shrinks about 30-45 times.
Run this at close-out, after the panel finished and was recorded, never while it runs (the JSONL is its resume record).

    .venvs/py-rust023/bin/python scripts/finalize_panel.py OUT [OUT ...] [--list FILE [--list FILE]]

For each OUT it checks that results.json covers every job's deals once each (offset..offset+n-1; for a list output,
Round 29 plan section 10, exactly the pinned manifest's (copy, arm, deal) pairs, counted with multiplicity, in the
results and in the checkpoints, the manifest's list hashes checked, and with `--list FILE` that file's bytes and
parse; a Round 29 output needs `--list` and keeps that evidence in finalized.json under `list_file`), then writes
results.json.gz and ckpt/<job>.jsonl.gz (gzip level 9, mtime 0, so the same input gives the same bytes), reads each
back and checks the sha256 of the decompressed bytes, records the original sha256 and size in OUT/finalized.json, and
only then removes the uncompressed file. `rust_shop_panel.py --record-from` reads results.json.gz too.
Before it writes anything it applies the joker reorder rule (owner, 22 Nov 2026; `ao_check.py`): an arm outside
`ao_check.LEGACY_NO_REORDER_ARMS` with no `ao_log` stream or no reorder event in its games is refused.
Read the files back with raw_files.read_bytes (either form).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ao_check  # noqa: E402
from raw_files import gzip_verified, read_bytes  # noqa: E402


LIST_KEY = "list_file"                                 # finalized.json: the raw-list evidence, not a compressed file


def check_complete(data: dict, label: str) -> None:
    """Every job in results.json plays deals offset..offset+n-1 once each."""
    lo, n = data.get("seed_offset"), data.get("n")
    if not isinstance(lo, int) or not isinstance(n, int) or not data.get("results"):
        raise SystemExit(f"{label}: no seed_offset, n or results")
    want = list(range(lo, lo + n))
    for r in data["results"]:
        if sorted(int(x["seed"]) for x in r["rows"]) != want:
            raise SystemExit(f"{label}: {r.get('agent')} {r.get('arm')} does not cover deals {lo}..{lo + n - 1} once each")


def list_pairs(out: Path, data: dict, list_file=None) -> dict | None:
    """A list output (results.json `seed_offset` None): the expected (copy, arm, deal) pairs from the pinned manifest's
    verified lists equal the results' pairs and the checkpoints' pairs exactly, multiplicity included; the manifest's
    list hash equals its lists and the results' `deal_list_sha256`; `list_file` (the committed list, or a sequence of
    them) hashes to the manifest's `file_sha256` (a manifest that pins several files by name in `files`, Round 34:
    exactly those sha256s, one file each) and together they parse to its lists. A Round 29 or Round 30 output
    (manifest tag `round29`, `round30`) and a manifest with `files` need `list_file`.
    Returns the raw-list evidence finalized.json keeps ({file_sha256, list_sha256, pairs}, and `files` when pinned),
    None without a file."""
    import hashlib
    from collections import Counter
    label = str(out)
    mp = out / "manifest.json"
    if not mp.exists():
        raise SystemExit(f"{label}: a list output without its pinned manifest.json")
    man = json.loads(mp.read_text())
    deals = man.get("deals") or {}
    lists = deals.get("lists")
    if not isinstance(lists, dict):
        raise SystemExit(f"{label}: the manifest pins no deal lists")
    sha = hashlib.sha256(json.dumps(lists, sort_keys=True).encode()).hexdigest()
    if sha != deals.get("list_sha256") or sha != data.get("deal_list_sha256"):
        raise SystemExit(f"{label}: the lists hash {sha}, manifest {deals.get('list_sha256')}, results "
                         f"{data.get('deal_list_sha256')}")
    if list_file is None and ("round29" in man or "round30" in man or "files" in deals):
        raise SystemExit(f"{label}: a list output whose manifest pins its list files is finalized with its committed "
                         f"list (--list FILE ...)")
    files = None if list_file is None else [list_file] if isinstance(list_file, (str, Path)) else list(list_file)
    if files is not None:
        raws = [Path(f).read_bytes() for f in files]
        pinned = sorted(deals["files"].values()) if isinstance(deals.get("files"), dict) else [deals.get("file_sha256")]
        if sorted(hashlib.sha256(r).hexdigest() for r in raws) != pinned:
            raise SystemExit(f"{label}: {[str(f) for f in files]} are not the pinned list file(s) (sha256)")
        parsed: dict[str, list[int]] = {a: [] for a in lists}
        for raw in raws:
            for line in raw.decode().splitlines():
                line = line.split("#", 1)[0].strip()
                if line:
                    agent, deal = line.split()
                    parsed.setdefault(agent, []).append(int(deal))
        if parsed != lists:
            raise SystemExit(f"{label}: {[str(f) for f in files]} do not parse to the pinned lists")
    arms = man.get("arms") or []
    want = Counter((a, arm, int(d)) for a, v in lists.items() for arm in arms for d in v)
    got = Counter((r.get("agent"), r.get("arm"), int(x["seed"])) for r in data["results"] for x in r["rows"])
    if got != want or data.get("n") != sum(len(v) for v in lists.values()):
        raise SystemExit(f"{label}: results pairs differ from the pinned list ({sum(got.values())} vs "
                         f"{sum(want.values())}; missing {sorted(want - got)[:3]}, extra {sorted(got - want)[:3]})")
    ck = ckpt_pairs(out, want)
    if ck != want:
        raise SystemExit(f"{label}: checkpoint pairs differ from the pinned list ({sum(ck.values())} vs "
                         f"{sum(want.values())}; missing {sorted(want - ck)[:3]}, extra {sorted(ck - want)[:3]})")
    if files is None:
        return None
    return {"file_sha256": deals.get("file_sha256"), **({"files": deals["files"]} if "files" in deals else {}),
            "list_sha256": sha, "pairs": sum(want.values())}


def ckpt_pairs(out: Path, want) -> "Counter":
    """The (agent, arm, deal) pairs in OUT/ckpt (each checkpoint read once, .jsonl or its .gz), counted with
    multiplicity; a checkpoint of no (agent, arm) job in `want` raises SystemExit."""
    from collections import Counter
    ck: Counter = Counter()
    jobs = sorted({(a, arm) for a, arm, _ in want}, key=lambda j: -len(f"{j[0]}_{j[1]}"))
    for name in sorted({f.name.split(".jsonl")[0] for f in (out / "ckpt").glob("*.jsonl*")}):
        job = next(((a, arm) for a, arm in jobs if name == f"{a}_{arm}" or name.startswith(f"{a}_{arm}_part")), None)
        if job is None:
            raise SystemExit(f"{out}: checkpoint {name} belongs to no listed job")
        for line in read_bytes(out / "ckpt" / f"{name}.jsonl").decode().splitlines():   # one copy (.jsonl or .gz)
            if line.strip():
                ck[(*job, int(json.loads(line)["row"]["seed"]))] += 1
    return ck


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


def finalize(out: Path, list_file: Path | None = None) -> dict:
    """Idempotent: a rerun after an interruption, or on a finished folder, completes the same work."""
    import os
    res = out / "results.json"
    if not res.exists() and not (out / "results.json.gz").exists():
        raise SystemExit(f"{out}: no results.json or results.json.gz (the panel did not finish)")
    data = json.loads(read_bytes(res))
    evidence = None
    if data.get("seed_offset") is None and "deal_list_sha256" in data:
        evidence = list_pairs(out, data, list_file)    # a list output (Round 27 / 28 / 29 lists)
    else:
        check_complete(data, str(res))
    ao_check.refuse(data, str(out), ao_check.LEGACY_NO_REORDER_ARMS)   # the never-drop rule, before anything is written
    for line in ao_check.summary(data, ao_check.LEGACY_NO_REORDER_ARMS):
        print(f"{out}: {line}")
    record = json.loads((out / "finalized.json").read_text()) if (out / "finalized.json").exists() else {}
    if evidence is not None:                           # the raw list checked (round29_check reads it back)
        record[LIST_KEY] = evidence
        write_record(out, record)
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
    p.add_argument("--list", type=Path, action="append", default=None, help="a committed list a single list output "
                   "played, once per file (checked against the pinned manifest's file sha256s and lists)")
    a = p.parse_args()
    if a.list is not None and len(a.out) != 1:
        raise SystemExit("--list names the list of one OUT")
    for out in a.out:
        rec = {k: v for k, v in finalize(out, a.list).items() if k != LIST_KEY}
        raw = sum(v["bytes"] for v in rec.values())
        gz = sum(v["gz_bytes"] for v in rec.values())
        print(f"{out}: {len(rec)} files, {raw / 1e6:.1f} MB -> {gz / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
