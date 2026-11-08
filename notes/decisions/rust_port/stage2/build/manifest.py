"""Write DATADIR/manifest.tsv for the Stage 2 test data (any Python; reads files only): per *.jsonl.gz and *.npz /
*.json file, its bytes, the sha256 of the file and of the decompressed content, the record count, and the game seeds
it holds (record `seed` fields; for every snapshot rng.seed) as "lo-hi (n distinct)".
Usage: manifest.py DATADIR"""
import gzip
import hashlib
import json
import os
import sys

d = sys.argv[1]
rows = []
for root, _, fs in sorted(os.walk(d)):
    for fn in sorted(fs):
        p = os.path.join(root, fn)
        rel = os.path.relpath(p, d)
        if rel == "manifest.tsv" or not fn.endswith((".jsonl.gz", ".npz", ".json")):
            continue
        raw = open(p, "rb").read()
        content = gzip.decompress(raw) if fn.endswith(".gz") else raw
        seeds, n = set(), ""
        if fn.endswith(".jsonl.gz"):
            n = 0
            for ln in content.decode().splitlines():
                r = json.loads(ln)
                n += 1
                if "seed" in r:
                    seeds.add(int(r["seed"]))
                if isinstance(r.get("snap"), dict):
                    seeds.add(int(r["snap"]["rng"]["seed"]))
        span = f"{min(seeds)}-{max(seeds)} ({len(seeds)})" if seeds else ""
        rows.append([rel, str(len(raw)), hashlib.sha256(raw).hexdigest(), hashlib.sha256(content).hexdigest(), str(n), span])
with open(os.path.join(d, "manifest.tsv"), "w") as f:
    f.write("file\tbytes\tsha256_file\tsha256_content\trecords\tseeds\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(f"{len(rows)} files")
