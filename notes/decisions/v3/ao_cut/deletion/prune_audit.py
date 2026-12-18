"""Drop reader_audit.tsv rows whose (file, line) no longer exists in the tree (deleted files, removed code)."""
import sys
from pathlib import Path
root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root / "scripts"))
import gzip_data_csv as gd
assert gd.ROOT == root, gd.ROOT
live = set(gd.audit())
p = gd.ALLOWLIST
lines = p.read_text().splitlines(keepends=True)
keep = [lines[0]] + [l for l in lines[1:] if tuple(l.rstrip("\n").split("\t")[:2]) in live]
print("dropped", len(lines) - len(keep))
for l in lines[1:]:
    if l not in keep: print("  ", l.split("\t")[0], "|", l.split("\t")[1][:70])
p.write_text("".join(keep))
