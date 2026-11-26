#!/usr/bin/env bash
# Round 33 landing (26 Nov 2026): the trial's offline readers, plus two that cover cells merged since 24 Nov.
# Usage: [PY=python] notes/decisions/data_csv_gz/landing/readers.sh OUTDIR   (from the repository root)
# - trial/readers_before_after.sh: unchanged (its all_cells pass globs data/*/shop_baseline/* only)
# - all_cells_deep: every cell at any depth (data/**/shop_baseline/*, e.g. data/jackdaw_0.2.3/shop26c/C2O/...)
# - failure_facts: shop26 Stage C close-out script (reads C2O cells); its committed .txt/.json must not change
set -u
OUT=$1; mkdir -p "$OUT"
PY=${PY:-.venvs/py-rust023/bin/python}
FAILED=0
PY=$PY notes/decisions/data_csv_gz/trial/readers_before_after.sh "$OUT" || FAILED=1
run() { local name=$1; shift; echo "== $name: $*" >&2; "$@" > "$OUT/$name.txt" 2>&1; local rc=$?
        echo "exit $rc" >> "$OUT/$name.txt"; [ $rc -eq 0 ] || { echo "FAILED $name (exit $rc)" >&2; FAILED=1; }; }
run all_cells_deep $PY -c "
import csv, hashlib, sys; sys.path.insert(0, 'scripts')
from pathlib import Path
import raw_files as rf
csv.field_size_limit(sys.maxsize)
n = 0
for cell in sorted(p for p in Path('data').glob('**/shop_baseline/*') if p.is_dir()):
    for f in rf.csv_files(cell):
        with rf.open_text(f, newline='') as fh:
            rows = list(csv.DictReader(fh))
        h = hashlib.sha256(repr(rows).encode()).hexdigest()[:16]
        print(f'{f}\t{len(rows)}\t{h}'); n += 1
print('files', n)"
FF=notes/decisions/rust_port/shop26/stageC/closeout
run failure_facts bash -c "$PY $FF/failure_facts.py >/dev/null && git diff --exit-code -- $FF/failure_facts.txt $FF/failure_facts.json && echo 'failure_facts.txt/.json identical to the committed files'"
exit $FAILED
