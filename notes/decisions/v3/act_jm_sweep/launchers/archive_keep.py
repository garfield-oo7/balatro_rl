"""Copy the kept files of jobs/v3_act_jm_sweep/ to archive/v3_act_jm_sweep/ and list what could then be deleted.

usage: python3 archive_keep.py NOTES_DIR [--dry-run]
Copies are APFS clones (`cp -c`: no extra disk until either copy changes), each verified by sha256 against its source.
Writes NOTES_DIR/archive_manifest.tsv (sha256, bytes, archive path, source path) and NOTES_DIR/delete_paths.txt (every
path under the job folder that is not kept, with bytes), and prints the totals. Deletes nothing. Rerunning skips files
already archived with the same sha256.

Kept: per run, final.zip, manifest.json, artifacts.jsonl, deals.jsonl and tb/; the checkpoints (.zip and .resume.pkl)
that a 30M or 60M panel loaded (the `model` path in its v3_eval.json); for a run with no final.zip, its newest checkpoint;
for jm_tanh, the checkpoint nearest 15M (the canary calibration's Fix A reference).
Every finalized eval panel (not the smoke), the training and eval logs, and the chain's scripts, plists and logs.
Not kept: the smoke runs and smoke panel, other checkpoints, and the job's checkout of the repository (it is commit
d05902b1, ancestor of v3-jm-heff-and-silu-build)."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

JOB = Path.home() / "personal_projects/balatro_rl/jobs/v3_act_jm_sweep"
ARC = Path.home() / "personal_projects/balatro_rl/archive/v3_act_jm_sweep"
RUNS = JOB / "run/runs/jackdaw_1.3.0"
CHAIN_FILES = ["STATE", "batches.tsv", "chain.sh", "chain_next.sh", "eval_batch.sh", "guard.sh", "train_batch.sh",
               "status", "chain.log", "chain.out", "chain.err", "chain2.out", "chain2.err",
               "balatro.v3actjm.chain.plist", "balatro.v3actjm.chain.plist.unloaded", "balatro.v3actjm.chain2.plist",
               "balatro.v3actjm.chain2.plist.unloaded"]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def tree(p: Path) -> list[Path]:
    return sorted(q for q in p.rglob("*") if q.is_file()) if p.is_dir() else ([p] if p.is_file() else [])


def ckpt_step(p: Path) -> int:
    return int(p.name.split("_")[1])


def keep_list() -> list[Path]:
    keep: list[Path] = []
    panels = [d for d in sorted((JOB / "run/eval").iterdir()) if d.is_dir() and not d.name.startswith("smoke")]
    for d in panels:
        assert (d / "finalized.json").exists(), f"{d} is not finalized"
        keep += tree(d)
        for c in json.loads((d / "v3_eval.json").read_text())["copies"].values():
            m = Path(c["model"])
            if m.parent.name == "ckpt":
                keep += [m, m.with_name(m.name.replace(".zip", ".resume.pkl"))]
    for r in sorted(RUNS.iterdir()):
        if r.name.startswith("smoke"):
            continue
        for f in ("final.zip", "manifest.json", "artifacts.jsonl", "deals.jsonl"):
            keep += tree(r / f)
        keep += tree(r / "tb")
        if not (r / "final.zip").exists():
            last = max((r / "ckpt").glob("ppo_*_steps.zip"), key=ckpt_step)
            keep += [last, last.with_name(last.name.replace(".zip", ".resume.pkl"))]
        if r.name.startswith("v3_actjm_jm_tanh_s"):   # silu_confirm/canary_calibration.py reads the one nearest 15M
            near = min((r / "ckpt").glob("ppo_*_steps.zip"), key=lambda p: abs(ckpt_step(p) - 15_000_000))
            keep += [near, near.with_name(near.name.replace(".zip", ".resume.pkl"))]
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
    """Each deleted file under its highest ancestor directory that holds no kept file, or alone when its own
    directory holds a kept file: {path: (bytes, files, is_dir)}."""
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
