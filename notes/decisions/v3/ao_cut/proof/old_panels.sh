#!/bin/bash
# Old results still read (design.md section 3.2): for each recorded 30M panel, the --summary-only readout, the
# panel_valid verdict and the export_rows rows, with this checkout's code. Read only; one panel at a time (each
# results.json is 233-336 MB, about 2-3 GB in memory).
# Usage: bash old_panels.sh OUTDIR   (run from the checkout root)
set -u
out=$1; mkdir -p "$out"
PY=.venvs/py-j130/bin/python
J=$HOME/personal_projects/balatro_rl/jobs
while read -r tag dir run recipe; do
  ev=$J/$dir
  $PY scripts/v3_eval.py --summary-only "$ev" > "$out/$tag.summary.txt" 2>&1; echo "$tag summary exit $?" >> "$out/status.txt"
  $PY scripts/panel_valid.py "$ev" --run "$run" > "$out/$tag.panel_valid.txt" 2>&1; echo "$tag panel_valid exit $?" >> "$out/status.txt"
  if [ "$recipe" != "-" ]; then
    $PY -I notes/decisions/v3/ablation_a/export_rows.py "$ev" "$recipe" 30000000 CODE > "$out/$tag.rows.csv" 2>&1; echo "$tag export exit $?" >> "$out/status.txt"
  fi
done <<'LIST'
v3_0 v3/run/eval/v3_0_30M_dev v3_0 v3.0
A v3a/run/eval/v3_0_myopic_30M_dev v3_0_myopic v3.0-myopic
A2 v3a2/run/eval/v3_0_short_30M_dev v3_0_short v3.0-short
v3_1 v31/run/eval/v3_1_30M_dev v3_1 -
LIST
