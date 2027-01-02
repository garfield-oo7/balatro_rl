"""Copy the files a finished campaign must keep from jobs/ to archive/, and prove each copy by sha256.

Usage: python3 notes/decisions/v3/champion_closeout/archive_copy.py HOME [--check]
HOME is the project home that holds jobs/ and archive/. Copies are APFS clones (cp -c). Nothing is ever overwritten
or removed: a file already in archive/ is only compared. --check re-reads both sides and writes nothing.
Each archive gets manifest.sha256.tsv (sha256, bytes, rel_path), the format of the older archives.
"""
import hashlib
import subprocess
import sys
from pathlib import Path

RUNS = "run/runs/jackdaw_1.3.0"
# (source folder under jobs/, archive folder, [(source path, path in the archive)])
PLAN = [
    ("v3_synergy_compact", "v3_synergy_compact",
     [(f"{RUNS}/v3_synergy_compact_s{k}", f"models/v3_synergy_compact_s{k}") for k in (1, 2, 3)]
     + [("eval", "eval"), ("logs", "logs"), ("screen/eval", "screen/eval"), ("screen/logs", "screen/logs")]),
    ("v3_anneal_200m", "v3_anneal_200m",
     [(f"{RUNS}/v3_anneal_200m_s{k}", f"models/v3_anneal_200m_s{k}") for k in (7, 8, 9)]
     + [("run/eval_v3_dev_200m", "eval/eval_v3_dev_200m"), ("run/runs/logs", "logs")]),
    ("v3_low_rate_tail", "v3_low_rate_tail",
     [(f"{RUNS}/v3_tail250_s{k}", f"models/v3_tail250_s{k}") for k in (1, 2, 3, 7, 8, 9)]
     + [(f"eval/{e}", f"eval/{e}") for e in ("champion_offers_dev", "v3_tail250_s1-3_dev", "v3_tail250_s7-9_dev")]
     + [("logs", "logs")]),
    ("v3_half_lr", "v3_half_lr",
     [(f"{RUNS}/v3_halflr_compact_s{k}", f"models/v3_halflr_compact_s{k}") for k in (13, 14, 15)]
     + [(f"{RUNS}/v3_halflr_anneal_s{k}", f"models/v3_halflr_anneal_s{k}") for k in (16, 17, 18)]
     + [(f"eval/{e}", f"eval/{e}") for e in ("v3_halflr_compact_dev", "v3_halflr_anneal_dev")]
     + [("logs", "logs")]),
    ("v3_copier_facts", "v3_copier_facts",
     [(f"{RUNS}/v3_cf250_s{k}", f"models/v3_cf250_s{k}") for k in (1, 2, 3, 7, 8, 9)]
     + [(f"eval/{e}", f"eval/{e}") for e in ("v3_cf250_s1-3_dev", "v3_cf250_s7-9_dev")]
     + [("logs", "logs")]),
    ("v3_long_horizon", "v3_long_horizon",
     [(f"{RUNS}/v3_gamma995_s{k}", f"models/v3_gamma995_s{k}") for k in range(19, 25)]
     + [(f"eval/{e}", f"eval/{e}") for e in ("v3_gamma995_s19-21_dev", "v3_gamma995_s22-24_dev", "v3_gamma995_s19-24_conf1")]
     + [("logs", "logs")]),
]


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def main() -> None:
    home, check = Path(sys.argv[1]).resolve(), "--check" in sys.argv
    for job, arc, parts in PLAN:
        root, rows = home / "archive" / arc, []
        if not (home / "jobs" / job).exists():
            print(f"{arc}: jobs/{job} is gone; check the archive against its manifest.sha256.tsv")
            continue
        for s, d in parts:
            src = home / "jobs" / job / s
            files = sorted(p for p in src.rglob("*") if p.is_file() and not p.is_symlink())
            if not files:
                raise SystemExit(f"nothing to keep in {src}")
            for p in files:
                q = root / d / p.relative_to(src)
                if not q.exists():
                    if check:
                        raise SystemExit(f"missing in archive: {q}")
                    q.parent.mkdir(parents=True, exist_ok=True)
                    subprocess.run(["cp", "-cp", str(p), str(q)], check=True)
                a, b = sha(p), sha(q)
                if a != b:
                    raise SystemExit(f"sha256 differs: {p} {q}")
                rows.append((b, q.stat().st_size, q.relative_to(root).as_posix()))
        if not check:
            text = "sha256\tbytes\trel_path\n" + "".join(f"{h}\t{n}\t{r}\n" for h, n, r in sorted(rows, key=lambda x: x[2]))
            m = root / "manifest.sha256.tsv"
            if m.exists() and not set(m.read_text().splitlines()) <= set(text.splitlines()):
                raise SystemExit(f"{m} lists files this copy does not hold; not overwriting")   # it may only grow
            m.write_text(text)
        print(f"{arc}: {len(rows)} files, {sum(n for _, n, _ in rows) / 2**20:.1f} MiB, all sha256 equal")


main()
