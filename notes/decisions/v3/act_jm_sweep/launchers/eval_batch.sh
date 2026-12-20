#!/bin/bash
# Score one batch's finals on V3_DEV (1,000 deals per copy, --fast-amx, joker-order check on), then ao_check,
# panel_valid (100M only, as the NA milestone evals), finalize_panel, and the --summary-only readout (holds the joker-order check; saved for every batch).
# No BALATRO_* switch is set (exact-FP32 eval route); PYTHONPATH keeps the isolated balatro_native (joker_moves).
# usage: eval_batch.sh BATCH [smoke|30M|60M]
#   default: 100M finals -> eval/v3_actjm_<B>_100M_dev
#   30M|60M: ckpt/ppo_<N>_steps.zip of each copy -> eval/v3_actjm_<B>_<N>_dev
#   smoke: smoke_actjm_<B>_s1/final.zip on V3_SMOKE --n 10
set -u
B=$1; MODE=${2:-full}
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_act_jm_sweep
cd "$J/run" || exit 1
for v in $(env | grep -o '^BALATRO_[A-Z0-9_]*'); do unset "$v"; done
export PYTHONPATH="$J/run/native/python"
PY=".venvs/py-j130-fast/bin/python"
R=runs/jackdaw_1.3.0
L="logs/$B"; mkdir -p "$L"
if [ "$MODE" = smoke ]; then
  RUN="smoke_actjm_$B"; MODELS="$R/${RUN}_s1/final.zip"; BLOCK="V3_SMOKE --n 10"; W=2; C=1; OUT="eval/${RUN}_smoke"
else
  RUN="v3_actjm_$B"
  case "$MODE" in
    full) TAG=100M; F() { echo "$R/${RUN}_s$1/final.zip"; } ;;
    30M) TAG=30M; F() { echo "$R/${RUN}_s$1/ckpt/ppo_30007296_steps.zip"; } ;;   # first 8,192-step boundary >= 30M
    60M) TAG=60M; F() { echo "$R/${RUN}_s$1/ckpt/ppo_60006400_steps.zip"; } ;;   # first boundary >= 60M
    *) echo "bad mode $MODE"; exit 2 ;;
  esac
  MODELS=""; for K in 1 2 3; do m=$(F $K); [ -f "$m" ] && MODELS="$MODELS $m"; done
  [ -n "$MODELS" ] || { echo "no models for $RUN $TAG"; exit 1; }
  BLOCK="V3_DEV"; OUT="eval/${RUN}_${TAG}_dev"
  N=$($PY scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); N=${N:-9}; [ "$N" -gt 12 ] && N=12
  W=$(( N / 3 * 3 )); [ "$W" -lt 3 ] && W=3; C=$(( W / 3 ))
fi
E="$L/eval_${RUN}_${MODE}"
echo "$(date -u +%FT%TZ) EVAL $RUN $MODE block=$BLOCK models=[$MODELS] workers=$W chunks=$C $(pmset -g batt | head -1)" | tee -a logs/supervisor.log
$PY scripts/v3_eval.py --models $MODELS --block $BLOCK --out "$OUT" --workers "$W" --chunks "$C" --fast-amx > "$E.log" 2>&1 || { echo "EVAL_FAIL $RUN $MODE" | tee -a logs/supervisor.log; exit 1; }
$PY scripts/ao_check.py "$OUT" > "${E}_ao_check.txt" 2>&1; ao=$?
pv=0; fz=0
if [ "$MODE" = full ]; then
  $PY scripts/panel_valid.py "$OUT" --run "$RUN" > "${E}_panel_valid.txt" 2>&1; pv=$?
fi
if [ "$MODE" != smoke ]; then
  $PY scripts/finalize_panel.py "$OUT" > "${E}_finalize.txt" 2>&1; fz=$?
fi
$PY scripts/v3_eval.py --summary-only "$OUT" > "${E}_summary.txt" 2>&1; sm=$?
echo "$(date -u +%FT%TZ) EVAL_DONE $RUN $MODE ao_check=$ao panel_valid=$pv finalize=$fz summary=$sm" | tee -a logs/supervisor.log
[ $ao -eq 0 ] && [ $pv -eq 0 ] && [ $fz -eq 0 ] && [ $sm -eq 0 ]
