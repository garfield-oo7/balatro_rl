#!/bin/bash
# Evaluate one arm's three 100M finals on V3_DEV (3 x 1,000 deals, --fast-amx, joker-order check on),
# then panel_valid, ao_check and finalize_panel. Runs with no BALATRO_* switch set, so every arm is scored
# by the same exact-FP32 eval route as the v3_noao100m baseline.
# usage: eval_arm.sh exact|b1b2 [smoke]   (smoke: smoke_na_<arm>_s1 on V3_SMOKE --n 10)
set -u
ARM=$1; MODE=${2:-full}
H=/Users/garfield007/personal_projects/balatro_rl
cd "$H/jobs/v3noao100m_na_$ARM/run" || exit 1
for v in $(env | grep -o '^BALATRO_[A-Z0-9_]*'); do unset "$v"; done
PY=".venvs/py-j130-fast/bin/python"
if [ "$MODE" = smoke ]; then
  RUN="smoke_na_$ARM"; MODELS="runs/jackdaw_1.3.0/${RUN}_s1/final.zip"; BLOCK="V3_SMOKE --n 10"; W=2; C=1
  OUT="eval/${RUN}_smoke"
else
  RUN="v3_noao100m_na_$ARM"; MODELS="runs/jackdaw_1.3.0/${RUN}_s1/final.zip runs/jackdaw_1.3.0/${RUN}_s2/final.zip runs/jackdaw_1.3.0/${RUN}_s3/final.zip"
  BLOCK="V3_DEV"; OUT="eval/${RUN}_100M_dev"
  N=$($PY scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); N=${N:-9}; [ "$N" -gt 12 ] && N=12
  W=$(( N / 3 * 3 )); [ "$W" -lt 3 ] && W=3; C=$(( W / 3 ))
fi
L="logs/eval_${RUN}"
echo "$(date -u +%FT%TZ) EVAL $RUN block=$BLOCK workers=$W chunks=$C $(pmset -g batt | head -1)" | tee -a logs/supervisor.log
$PY scripts/v3_eval.py --models $MODELS --block $BLOCK --out "$OUT" --workers "$W" --chunks "$C" --fast-amx > "$L.log" 2>&1 || { echo "EVAL_FAIL"; exit 1; }
$PY scripts/ao_check.py "$OUT" > "${L}_ao_check.txt" 2>&1; ao=$?
pv=0
if [ "$MODE" != smoke ]; then
  $PY scripts/panel_valid.py "$OUT" --run "$RUN" > "${L}_panel_valid.txt" 2>&1; pv=$?
  $PY scripts/finalize_panel.py "$OUT" > "${L}_finalize.txt" 2>&1; fz=$?
else fz=0; fi
echo "$(date -u +%FT%TZ) EVAL_DONE $RUN ao_check=$ao panel_valid=$pv finalize=$fz" | tee -a logs/supervisor.log
[ $ao -eq 0 ] && [ $pv -eq 0 ] && [ $fz -eq 0 ]
