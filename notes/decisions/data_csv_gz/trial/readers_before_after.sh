#!/usr/bin/env bash
# Section 6.2 of plan.md: offline readers on recorded shop_baseline folders, run before and after the trial conversion.
# Usage: [PY=python] notes/decisions/data_csv_gz/trial/readers_before_after.sh OUTDIR   (from the repository root)
set -u
OUT=$1; mkdir -p "$OUT"
PY=${PY:-.venvs/py-rust023/bin/python}
"$PY" -c "import jackdaw" || { echo "no working Python at PY=$PY" >&2; exit 2; }
FAILED=0
run() { local name=$1; shift; echo "== $name: $*" >&2; "$@" > "$OUT/$name.txt" 2>&1; local rc=$?
        echo "exit $rc" >> "$OUT/$name.txt"; [ $rc -eq 0 ] || { echo "FAILED $name (exit $rc)" >&2; FAILED=1; }; }
run boss_list   $PY scripts/boss_list.py --deals 966000-966599 --check data/round27_rr78_966000/shop_baseline
run obelisk     $PY scripts/shop16_check.py obelisk --arms AO LH2AO
run board_facts $PY scripts/shop20_board_facts.py --out "$OUT/board"
run r29_pins    $PY -c "
import sys; sys.path.insert(0, 'scripts')
import round29_check as c
c.check_repo_pins('notes/decisions/rust_port/round29/smoke/pins.sha256')
print('repo pins match:', *[f'{c.rf.content_sha256(c.ROOT / p)}  {p}' for p in c.REPO_PINS], sep='\n')"
run all_cells   $PY -c "
import csv, hashlib, sys; sys.path.insert(0, 'scripts')
from pathlib import Path
import raw_files as rf
n = 0
for cell in sorted(p for p in Path('data').glob('*/shop_baseline/*') if p.is_dir()):
    for f in rf.csv_files(cell):
        rows = list(csv.DictReader(rf.open_text(f)))
        h = hashlib.sha256(repr(rows).encode()).hexdigest()[:16]
        print(f'{f}\t{len(rows)}\t{h}'); n += 1
print('files', n)"
echo done >&2
exit $FAILED
