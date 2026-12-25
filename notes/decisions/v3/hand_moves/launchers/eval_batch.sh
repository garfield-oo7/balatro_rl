#!/bin/bash
# Score one batch of v3_hand_moves on V3_DEV (1,000 deals per copy, exact-FP32 --fast-amx, joker-order check on).
# Scores final (200M) plus 100M and 150M milestones when kept checkpoints exist.
# V3_CONF_1 and V3_CONF_2 are strictly untouched.
# usage: eval_batch.sh BATCH
set -u
B=$1
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_hand_moves
ROW=$(awk -F'\t' -v b="$B" '$2==b' "$J/batches.tsv")
[ -n "$ROW" ] || { echo "unknown batch $B"; exit 2; }
ARM=$(echo "$ROW" | cut -f3); SEEDS=$(echo "$ROW" | cut -f4)
cd "$J/run" || exit 1
for v in $(env | grep -o '^BALATRO_[A-Z0-9_]*'); do unset "$v"; done
export PYTHONPATH="$J/run/native/python"
PY=".venvs/py-j130-fast/bin/python"

# Enforce approved compute window: through 11:00 SGT on 2026-12-26 (owner exception), 08:00 SGT otherwise.
check_window() {
  [ "${ALLOW_DAYTIME_OVERRIDE:-0}" = "1" ] && return 0
  local sgt_date sgt_h cutoff_h
  sgt_date=$(TZ=Asia/Singapore date +%Y-%m-%d)
  sgt_h=$((10#$(TZ=Asia/Singapore date +%H)))
  cutoff_h=8
  [ "$sgt_date" = "2026-12-26" ] && cutoff_h=11
  if [ "$sgt_h" -ge "$cutoff_h" ] && [ "$sgt_h" -lt 23 ]; then
    echo "REFUSING TO EVAL $B outside approved compute window (cutoff ${cutoff_h}:00 SGT, now SGT $(TZ=Asia/Singapore date +%H:%M))" >&2
    return 98
  fi
  return 0
}
check_window || exit 98

# Pre-flight: verify isolated hand-moves native extension loads from $J/run/native/python and supports both flags.
"$PY" - "$J/run/native/python" <<'PYEOF' || { echo "FATAL: isolated hand-moves balatro_native extension check failed" >&2; exit 2; }
import pathlib, sys
import balatro_native as bn
import balatro_native._native as nat
expected = pathlib.Path(sys.argv[1]).resolve() / "balatro_native"
actual = pathlib.Path(nat.__file__).resolve().parent
assert actual == expected, f"Loaded _native from {actual}, expected isolated {expected}"
e = bn.NativeEnv(obs_version="v3", actions=2304, honest_menu=True, discard_menu=True,
                 shop_actions=True, max_steps=100, reward_mode="v3", shop_visit_cap=30,
                 joker_moves=True, hand_moves=True)
assert e.joker_moves and e.hand_moves, "NativeEnv did not enable joker_moves + hand_moves"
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
if [ $ao -ne 0 ] || [ $pv -ne 0 ] || [ $fz -ne 0 ] || [ $sm -ne 0 ]; then
  exit 1
fi
echo "seeds=$SEEDS ao_check=0 panel_valid=0 finalize=0 summary=0 $(date -u +%FT%TZ)" > "$OUT.VALID"

# Also score 100M and 150M milestones on V3_DEV while inside the compute window.
find_milestone_ckpt() {
  local run_dir=$1 target=$2
  $PY - "$run_dir" "$target" <<'PYEOF'
import re, sys
from pathlib import Path
rd = Path(sys.argv[1]) / "ckpt"
target = int(sys.argv[2])
best = None
if rd.is_dir():
    for p in rd.glob("ppo_*_steps.zip"):
        m = re.fullmatch(r"ppo_(\d+)_steps\.zip", p.name)
        if not m:
            continue
        step = int(m.group(1))
        if abs(step - target) <= 2_000_000:
            cand = (abs(step - target), step, str(p))
            if best is None or cand < best:
                best = cand
if best is None:
    raise SystemExit(1)
print(best[2])
PYEOF
}

for M_LABEL in 100m 150m; do
  if [ "$M_LABEL" = "100m" ]; then M_TARGET=100000000; else M_TARGET=150000000; fi
  if ! check_window; then
    echo "$(date -u +%FT%TZ) MILESTONE_SKIP $B $M_LABEL (outside compute window)" | tee -a logs/supervisor.log
    break
  fi
  M_MODELS=""; all_ok=1
  for K in $SEEDS; do
    ck=$(find_milestone_ckpt "$R/${RUN}_s$K" "$M_TARGET") || { all_ok=0; break; }
    M_MODELS="$M_MODELS $ck"
  done
  [ "$all_ok" -eq 1 ] || { echo "$(date -u +%FT%TZ) MILESTONE_MISSING $B $M_LABEL" | tee -a logs/supervisor.log; continue; }
  M_OUT="eval/${RUN}_s$1-${!#}_${B}_${M_LABEL}_dev"
  M_E="$L/eval_${RUN}_${M_LABEL}"
  echo "$(date -u +%FT%TZ) EVAL_MILESTONE $B $M_LABEL block=V3_DEV models=[$M_MODELS] workers=$W chunks=$C $(pmset -g batt | head -1)" | tee -a logs/supervisor.log
  $PY scripts/v3_eval.py --models $M_MODELS --block V3_DEV --out "$M_OUT" --workers "$W" --chunks "$C" --fast-amx > "$M_E.log" 2>&1 || { echo "MILESTONE_EVAL_FAIL $B $M_LABEL" | tee -a logs/supervisor.log; continue; }
  $PY scripts/ao_check.py "$M_OUT" > "${M_E}_ao_check.txt" 2>&1; mao=$?
  $PY scripts/finalize_panel.py "$M_OUT" > "${M_E}_finalize.txt" 2>&1; mfz=$?
  $PY scripts/v3_eval.py --summary-only "$M_OUT" > "${M_E}_summary.txt" 2>&1; msm=$?
  echo "$(date -u +%FT%TZ) MILESTONE_DONE $B $M_LABEL ao_check=$mao finalize=$mfz summary=$msm" | tee -a logs/supervisor.log
done

exit 0
