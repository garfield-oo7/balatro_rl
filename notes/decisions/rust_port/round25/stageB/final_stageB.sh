#!/bin/bash
# shop25 Stage B final analysis (plan section 5): validity, then stage-b, on the `done` rows of the reconciled manifest.
# Run from the repo root on Linux after every chunk is pulled, spot-checked and marked done. Outputs are never overwritten.
set -e -o pipefail
PY=~/.cache/jdvenvs/py-rust023/bin/python; J=$HOME/personal_projects/balatro_rl/jobs/shop25; D=notes/decisions/rust_port/round25
M=$D/chunks.tsv; CC="A1 amendment row 2026-11-19"
R=$(awk -F'\t' -v J="$J" '$6=="done" {print J "/" $5 "/results.json.gz"}' $M)
[ "$(echo "$R" | wc -l)" = 26 ] || { echo "expected 26 done chunks, got $(echo "$R" | wc -l)"; exit 1; }
for f in $R; do test -s "$f"; done
$PY scripts/shop25_check.py validity --stage B --results $R --expected $D/stageA/E25B.json --json-out $D/stageB/VB.json \
  --sizing $D/stageA/sizing.json --council-confirmed "$CC" --manifest $M | tee $D/stageB/validityB.txt
$PY scripts/shop25_check.py stage-b --results $R --validity $D/stageB/VB.json --out $D/stageB/readoutB.json \
  --sizing $D/stageA/sizing.json --council-confirmed "$CC"
