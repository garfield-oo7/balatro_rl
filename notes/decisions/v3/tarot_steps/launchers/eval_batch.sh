#!/bin/bash
# Score one batch of v3_arm_t_tarot on V3_DEV (1,000 deals per copy, exact-FP32 --fast-amx, joker-order check on).
# usage: eval_batch.sh BATCH
set -u
B=$1
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_arm_t_tarot
ROW=$(awk -F'\t' -v b="$B" '$2==b' "$J/batches.tsv")
[ -n "$ROW" ] || { echo "unknown batch $B"; exit 2; }
ARM=$(echo "$ROW" | cut -f3); SEEDS=$(echo "$ROW" | cut -f4)
cd "$J/run" || exit 1
for v in $(env | grep -o '^BALATRO_[A-Z0-9_]*'); do unset "$v"; done
export PYTHONPATH="$J/run/native/python"
PY=".venvs/py-j130-fast/bin/python"

# Enforce approved 23:00-08:00 SGT compute window unless explicitly overridden.
if [ "${ALLOW_DAYTIME_OVERRIDE:-0}" != "1" ]; then
  SGT_H=$((10#$(TZ=Asia/Singapore date +%H)))
  if [ "$SGT_H" -ge 8 ] && [ "$SGT_H" -lt 23 ]; then
    echo "REFUSING TO EVAL $B outside approved 23:00-08:00 SGT compute window (now SGT $(TZ=Asia/Singapore date +%H:%M))" >&2
    exit 98
  fi
fi

# Pre-flight: verify isolated arm T native extension loads from $J/run/native/python and supports both flags.
"$PY" - "$J/run/native/python" <<'PYEOF' || { echo "FATAL: isolated arm T balatro_native extension check failed" >&2; exit 2; }
import pathlib, sys
import balatro_native as bn
import balatro_native._native as nat
expected = pathlib.Path(sys.argv[1]).resolve() / "balatro_native"
actual = pathlib.Path(nat.__file__).resolve().parent
assert actual == expected, f"Loaded _native from {actual}, expected isolated {expected}"
e = bn.NativeEnv(obs_version="v3", actions=2304, honest_menu=True, discard_menu=True,
                 shop_actions=True, max_steps=100, reward_mode="v3", shop_visit_cap=30,
                 joker_moves=True, tarot_steps=True)
assert e.joker_moves and e.tarot_steps, "NativeEnv did not enable joker_moves + tarot_steps"
PYEOF

RUN="v3_${ARM}"; R=runs/jackdaw_1.3.0
L="logs/$B"; mkdir -p "$L"
MODELS=""; for K in $SEEDS; do m="$R/${RUN}_s$K/final.zip"; [ -f "$m" ] || { echo "missing $m"; exit 1; }; MODELS="$MODELS $m"; done
set -- $SEEDS; OUT="eval/${RUN}_s$1-${!#}_${B}_dev"
N=$($PY scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); N=${N:-9}; [ "$N" -gt 12 ] && N=12
W=$(( N / 3 * 3 )); [ "$W" -lt 3 ] && W=3; C=$(( W / 3 ))
E="$L/eval_${RUN}_$(echo $SEEDS | tr -d ' ')"
rm -f "$OUT.VALID"
echo "$(date -u +%FT%TZ) EVAL $B block=V3_DEV models=[$MODELS] workers=$W chunks=$C PYTHONPATH=$PYTHONPATH $(pmset -g batt | head -1)" | tee -a logs/supervisor.log
$PY scripts/v3_eval.py --models $MODELS --block V3_DEV --out "$OUT" --workers "$W" --chunks "$C" --fast-amx > "$E.log" 2>&1 || { echo "EVAL_FAIL $B" | tee -a logs/supervisor.log; exit 1; }
$PY scripts/ao_check.py "$OUT" > "${E}_ao_check.txt" 2>&1; ao=$?
$PY scripts/panel_valid.py "$OUT" --run "$RUN" --seeds $SEEDS > "${E}_panel_valid.txt" 2>&1; pv=$?
$PY scripts/finalize_panel.py "$OUT" > "${E}_finalize.txt" 2>&1; fz=$?
$PY scripts/v3_eval.py --summary-only "$OUT" > "${E}_summary.txt" 2>&1; sm=$?
echo "$(date -u +%FT%TZ) EVAL_DONE $B ao_check=$ao panel_valid=$pv finalize=$fz summary=$sm" | tee -a logs/supervisor.log
rm -f "$OUT.VALID"
if [ $ao -eq 0 ] && [ $pv -eq 0 ] && [ $fz -eq 0 ] && [ $sm -eq 0 ]; then
  echo "seeds=$SEEDS ao_check=0 panel_valid=0 finalize=0 summary=0 $(date -u +%FT%TZ)" > "$OUT.VALID"
  exit 0
fi
exit 1
