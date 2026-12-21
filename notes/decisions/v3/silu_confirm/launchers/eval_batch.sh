#!/bin/bash
# Score one confirmation batch's three finals on V3_DEV (1,000 deals per copy, --fast-amx, joker-order check on), then
# ao_check, panel_valid (with the batch's seeds), finalize_panel and the --summary-only readout. STAGED (prereg:
# notes/decisions/v3/silu_confirm/prereg.md). No BALATRO_* switch is set: the exact-FP32 evaluation route.
# usage: eval_batch.sh BATCH        (a noao_* batch of batches.tsv; the canary is read by canary_check.py instead)
#   -> eval/v3_silucf_<ARM>_s<first>-<last>_100M_dev, e.g. eval/v3_silucf_noao_silu_s10-12_100M_dev, plus a .VALID marker when every check passed
set -u
B=$1
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_silu_confirm
ROW=$(awk -F'\t' -v b="$B" '$2==b' "$J/batches.tsv")
[ -n "$ROW" ] || { echo "unknown batch $B"; exit 2; }
case "$B" in canary_*) echo "the canary is not evaluated on V3_DEV"; exit 2 ;; esac
ARM=$(echo "$ROW" | cut -f3); SEEDS=$(echo "$ROW" | cut -f4)
cd "$J/run" || exit 1
for v in $(env | grep -o '^BALATRO_[A-Z0-9_]*'); do unset "$v"; done
export PYTHONPATH="$J/run/native/python"
PY=".venvs/py-j130-fast/bin/python"
RUN="v3_silucf_$ARM"; R=runs/jackdaw_1.3.0
L="logs/$B"; mkdir -p "$L"
MODELS=""; for K in $SEEDS; do m="$R/${RUN}_s$K/final.zip"; [ -f "$m" ] || { echo "missing $m"; exit 1; }; MODELS="$MODELS $m"; done
set -- $SEEDS; OUT="eval/${RUN}_s$1-${!#}_100M_dev"
N=$($PY scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); N=${N:-9}; [ "$N" -gt 12 ] && N=12
W=$(( N / 3 * 3 )); [ "$W" -lt 3 ] && W=3; C=$(( W / 3 ))
E="$L/eval_${RUN}_$(echo $SEEDS | tr -d ' ')"
rm -f "$OUT.VALID"   # an attempt that fails at any step below leaves no marker from an earlier attempt
echo "$(date -u +%FT%TZ) EVAL $B block=V3_DEV models=[$MODELS] workers=$W chunks=$C $(pmset -g batt | head -1)" | tee -a logs/supervisor.log
$PY scripts/v3_eval.py --models $MODELS --block V3_DEV --out "$OUT" --workers "$W" --chunks "$C" --fast-amx > "$E.log" 2>&1 || { echo "EVAL_FAIL $B" | tee -a logs/supervisor.log; exit 1; }
$PY scripts/ao_check.py "$OUT" > "${E}_ao_check.txt" 2>&1; ao=$?
$PY scripts/panel_valid.py "$OUT" --run "$RUN" --seeds $SEEDS > "${E}_panel_valid.txt" 2>&1; pv=$?
$PY scripts/finalize_panel.py "$OUT" > "${E}_finalize.txt" 2>&1; fz=$?
$PY scripts/v3_eval.py --summary-only "$OUT" > "${E}_summary.txt" 2>&1; sm=$?
echo "$(date -u +%FT%TZ) EVAL_DONE $B ao_check=$ao panel_valid=$pv finalize=$fz summary=$sm" | tee -a logs/supervisor.log
rm -f "$OUT.VALID"
if [ $ao -eq 0 ] && [ $pv -eq 0 ] && [ $fz -eq 0 ] && [ $sm -eq 0 ]; then
  # readout.py scores only panels with this marker: every check above passed for these seeds.
  echo "seeds=$SEEDS ao_check=0 panel_valid=0 finalize=0 summary=0 $(date -u +%FT%TZ)" > "$OUT.VALID"
  exit 0
fi
exit 1
