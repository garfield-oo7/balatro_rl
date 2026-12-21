"""Copy the kept files of jobs/v3_silu_confirm/ to archive/v3_silu_confirm/ and list what could then be deleted.

usage: python3 archive_keep.py NOTES_DIR [--dry-run]
Copies are APFS clones (`cp -c -p`: no extra disk until either copy changes), each verified by sha256 against its
source. Writes NOTES_DIR/archive_manifest.tsv and NOTES_DIR/delete_paths.txt, and prints the totals. Deletes nothing.

Kept: per non-smoke run (3 canary copies + 12 confirmation copies), final.zip, manifest.json, artifacts.jsonl,
deals.jsonl and tb/; all 4 finalized V3_DEV panels (not the smoke panel); all training/eval/guard logs; the chain's
scripts, plists, STATE, status/, launch_log.tsv, canary_check.json, readout.json, readout.txt, chain logs, and
v3_silu_confirm_report.html.
Not kept: smoke runs and smoke panel, intermediate 1M-step checkpoints, and the job's detached checkout of 1892563d."""
import hashlib
import subprocess
import sys
from pathlib import Path

JOB = Path.home() / "personal_projects/balatro_rl/jobs/v3_silu_confirm"
ARC = Path.home() / "personal_projects/balatro_rl/archive/v3_silu_confirm"
RUNS = JOB / "run/runs/jackdaw_1.3.0"
CHAIN_FILES = [
    "STATE", "batches.tsv", "chain.sh", "eval_batch.sh", "guard.sh", "train_batch.sh",
    "canary_check.py", "readout.py", "canary_check.json", "readout.json", "readout.txt",
    "launch_log.tsv", "status", "chain.log", "chain.out", "chain.err",
    "balatro.v3silucf.chain.plist", "balatro.v3silucf.chain.plist.unloaded",
    "v3_silu_confirm_report.html",
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def tree(p: Path) -> list[Path]:
    return sorted(q for q in p.rglob("*") if q.is_file()) if p.is_dir() else ([p] if p.is_file() else [])


def keep_list() -> list[Path]:
    keep: list[Path] = []
    panels = [d for d in sorted((JOB / "run/eval").iterdir()) if d.is_dir() and not d.name.startswith("smoke")]
    for d in panels:
        assert (d / "finalized.json").exists(), f"{d} is not finalized"
        keep += tree(d)
        valid_marker = d.with_name(d.name + ".VALID")
        if valid_marker.is_file():
            keep.append(valid_marker)
    for r in sorted(RUNS.iterdir()):
        if r.name.startswith("smoke"):
            continue
        for f in ("final.zip", "manifest.json", "artifacts.jsonl", "deals.jsonl"):
            keep += tree(r / f)
        keep += tree(r / "tb")
    keep += tree(JOB / "run/logs")
    for f in CHAIN_FILES:
        keep += tree(JOB / f)
    seen, out = set(), []
    for p in keep:
        assert p.is_file(), p
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def delete_groups(delete: list[Path], keep: list[Path]) -> dict[Path, tuple[int, int, bool]]:
    held = {a for k in keep for a in k.parents}
    groups: dict[Path, tuple[int, int, bool]] = {}
    for p in delete:
        top = p
        while top.parent != JOB and top.parent not in held:
            top = top.parent
        b, n, _ = groups.get(top, (0, 0, top != p))
        groups[top] = (b + p.lstat().st_size, n + 1, top != p)
    return groups


def main() -> None:
    notes, dry = Path(sys.argv[1]), "--dry-run" in sys.argv
    keep = keep_list()
    rows, kept_bytes = [], 0
    for src in keep:
        dst = ARC / src.relative_to(JOB if not str(src).startswith(str(JOB / "run")) else JOB / "run")
        s = sha256(src)
        if not dry:
            if not (dst.is_file() and sha256(dst) == s):
                dst.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(["cp", "-c", "-p", str(src), str(dst)], check=True)
            assert sha256(dst) == s, f"read-back mismatch {dst}"
        n = src.stat().st_size
        kept_bytes += n
        rows.append(f"{s}\t{n}\t{dst}\t{src}")
    keep_set = set(keep)
    every = [p for p in JOB.rglob("*") if p.is_file() or p.is_symlink()]
    delete = [p for p in every if p not in keep_set]
    del_bytes = sum(p.lstat().st_size for p in delete)
    total = sum(p.lstat().st_size for p in every)
    groups = delete_groups(delete, keep)
    if not dry:
        (notes / "archive_manifest.tsv").write_text("sha256\tbytes\tarchive\tsource\n" + "\n".join(rows) + "\n")
        (notes / "delete_paths.txt").write_text(
            f"# Everything under {JOB} after the archive copy: {len(every)} files, {total} bytes.\n"
            f"# Kept (cloned to {ARC}, sha256 in archive_manifest.tsv): {len(keep)} files, {kept_bytes} bytes.\n"
            f"# Not kept (listed below): {len(delete)} files, {del_bytes} bytes. Deleting the whole job folder frees about\n"
            f"# these bytes; the kept files' blocks stay in use by their archive clones.\n"
            f"# One line per path: bytes, files, path (a directory line covers everything under it; none of it is kept).\n"
            + "".join(f"{b}\t{n}\t{p}{'/' if d else ''}\n" for p, (b, n, d) in sorted(groups.items())))
    print(f"files {len(every)} ({total / 1e9:.2f} GB); kept {len(keep)} ({kept_bytes / 1e9:.2f} GB); "
          f"not kept {len(delete)} ({del_bytes / 1e9:.2f} GB){' [dry run]' if dry else ''}")


if __name__ == "__main__":
    main()
