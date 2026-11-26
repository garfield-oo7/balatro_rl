"""shop26 Stage C close-out: reconcile finalized (compressed) panel outputs against the pre-copy source inventory.

The Sol trail review (blocking 5) asked for this gate before any job source is removed. For each OUT=PREFIX pair,
every file the source inventory lists under PREFIX must be in OUT either unchanged (same sha256) or as FILE.gz whose
decompressed bytes hash to the inventory's sha256, with OUT/finalized.json recording that same sha256 and size.
The .gz files are decompressed here independently of finalize_panel's own read-back. Files in OUT that the inventory
does not list are reported (finalized.json is expected). Writes the post-compression sha256 list of every file now in
each OUT (paths as PREFIX/...), so the new `.gz` path list can be committed.

    python3 reconcile_finalized.py SOURCE_LIST.sha256.gz OUT=PREFIX [OUT=PREFIX ...] --post POST.sha256 [--json R.json]

SOURCE_LIST is `notes/decisions/disk/backup/shop26c/mac_jobs_shop26c_source.sha256.gz` (lines `sha  ./path`).
Exit status 0 only when every OUT reconciles.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import sys
from pathlib import Path

CHUNK = 1 << 20


def sha_of(fh) -> tuple[str, int]:
    h, n = hashlib.sha256(), 0
    for b in iter(lambda: fh.read(CHUNK), b""):
        h.update(b)
        n += len(b)
    return h.hexdigest(), n


def load_ref(path: Path) -> dict[str, str]:
    ref = {}
    with gzip.open(path, "rt") as f:
        for line in f:
            sha, p = line.rstrip("\n").split("  ", 1)
            ref[p[2:] if p.startswith("./") else p] = sha
    return ref


def reconcile(out: Path, prefix: str, ref: dict[str, str], post: list[str]) -> dict:
    prefix = prefix.rstrip("/") + "/"
    want = {p[len(prefix):]: s for p, s in ref.items() if p.startswith(prefix)}
    fin = json.loads((out / "finalized.json").read_text()) if (out / "finalized.json").exists() else {}
    rep = {"out": str(out), "prefix": prefix, "listed": len(want), "unchanged": 0, "compressed": 0,
           "bad": [], "missing": [], "unlisted": []}
    seen = set()
    for rel, sha in sorted(want.items()):
        f, gz = out / rel, out / (rel + ".gz")
        if f.exists():
            with open(f, "rb") as fh:
                got, _ = sha_of(fh)
            seen.add(rel)
            if got == sha:
                rep["unchanged"] += 1
            else:
                rep["bad"].append([rel, "unchanged file differs"])
        elif gz.exists():
            with gzip.open(gz, "rb") as fh:
                got, n = sha_of(fh)
            seen.add(rel + ".gz")
            rec = fin.get(rel, {})
            if got != sha:
                rep["bad"].append([rel, "decompressed bytes differ from the inventory"])
            elif rec.get("sha256") != sha or rec.get("bytes") != n:
                rep["bad"].append([rel, "finalized.json record differs"])
            else:
                rep["compressed"] += 1
        else:
            rep["missing"].append(rel)
    for f in sorted(p for p in out.rglob("*") if p.is_file()):
        rel = f.relative_to(out).as_posix()
        with open(f, "rb") as fh:
            post.append(f"{sha_of(fh)[0]}  {prefix}{rel}")
        if rel not in seen:
            rep["unlisted"].append(rel)
    rep["ok"] = not rep["bad"] and not rep["missing"] and set(rep["unlisted"]) <= {"finalized.json"}
    return rep


def main() -> None:
    args = sys.argv[1:]
    post_path = Path(args[args.index("--post") + 1])
    json_path = Path(args[args.index("--json") + 1]) if "--json" in args else None
    skip = {i for i, a in enumerate(args) if a in ("--post", "--json")}
    skip |= {i + 1 for i in skip}
    pos = [a for i, a in enumerate(args) if i not in skip]
    ref = load_ref(Path(pos[0]))
    post: list[str] = []
    reps = []
    for pair in pos[1:]:
        out, prefix = pair.split("=", 1)
        r = reconcile(Path(out).expanduser(), prefix, ref, post)
        reps.append(r)
        print(f"{r['out']}: listed {r['listed']}, unchanged {r['unchanged']}, compressed {r['compressed']}, "
              f"bad {r['bad']}, missing {r['missing']}, unlisted {r['unlisted']}, ok {r['ok']}")
    post_path.write_text("\n".join(post) + "\n")
    ok = all(r["ok"] for r in reps)
    print("RECONCILED:", ok)
    if json_path:
        json_path.write_text(json.dumps({"reconciled": ok, "outs": reps}, indent=1) + "\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
