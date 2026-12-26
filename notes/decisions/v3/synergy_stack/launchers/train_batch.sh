#!/bin/bash
# Train v3_synergy_stack (3-way Pure-RL Synergy Stack: --joker-moves --tarot-steps --hand-moves --hmove-anchor [+ --jmove-anchor]).
# Prereg: notes/decisions/v3/synergy_stack/prereg.md.
# usage: train_batch.sh BATCH [full|smoke|resume]
# Exit codes: 0 = all copies reached final.zip; 10 = clean resumable --stop-at window cutoff; non-zero = error/guard stop.
set -u
B=$1; MODE=${2:-full}
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_stack_v2
ROW=$(awk -F'\t' -v b="$B" '$2==b' "$J/batches.tsv")
[ -n "$ROW" ] || { echo "unknown batch $B"; exit 2; }
ARM=$(echo "$ROW" | cut -f3); SEEDS=$(echo "$ROW" | cut -f4); STEPS=$(echo "$ROW" | cut -f5); EXTRA=$(echo "$ROW" | cut -f6)
cd "$J/run" || exit 1
PY=".venvs/py-j130-fast/bin/python"
export PYTHONPATH="$J/run/native/python"
export BALATRO_MPS_HYBRID=1 BALATRO_AMX_ACTOR=1 BALATRO_METAL_TRAIN=1 BALATRO_PINGPONG=1 BALATRO_AMX_THREADS=2 \
  BALATRO_GPU_FLOCK=1 BALATRO_METAL_NA=1 BALATRO_METAL_FAST_TANH=1 BALATRO_AMX_FAST_TANH=1 \
  BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0

# Pre-flight: verify isolated 3-way native extension loads from $J/run/native/python and supports all 3 flags.
"$PY" - "$J/run/native/python" <<'PYEOF' || { echo "FATAL: isolated 3-way balatro_native extension check failed" >&2; exit 2; }
import pathlib, sys
import balatro_native as bn
import balatro_native._native as nat
expected = pathlib.Path(sys.argv[1]).resolve() / "balatro_native"
actual = pathlib.Path(nat.__file__).resolve().parent
assert actual == expected, f"Loaded _native from {actual}, expected isolated {expected}"
e = nat.NativeVecEnv(["PREFLIGHTx0"], obs_version="v3", actions=2304, honest_menu=True, discard_menu=True,
                    shop_actions=True, max_steps=100, reward_mode="v3", shop_visit_cap=30,
                    joker_moves=True, tarot_steps=True, hand_moves=True, threads=1)
assert e.joker_moves(0) and e.tarot_steps(0) and e.hand_moves(0), "NativeVecEnv did not enable all 3 synergy flags"
PYEOF

# Extended compute window ONLY on morning of 2026-12-27 (through 11:30 SGT = 09:00 IST);
# standard 23:00-08:00 SGT on all other dates.
is_ext_morning() {
  local d hm
  d=$(TZ=Asia/Singapore date +%Y-%m-%d)
  hm=$((10#$(TZ=Asia/Singapore date +%H%M)))
  [ "$d" = "2026-12-27" ] && [ "$hm" -lt 1200 ]
}

latest_resume_ckpt() {
  local run_dir=$1
  $PY - "$run_dir" <<'PYEOF'
import json, re, sys
from pathlib import Path
rd = Path(sys.argv[1])
ledger = rd / "artifacts.jsonl"
best = None
if ledger.is_file():
    for line in ledger.read_text().splitlines():
        try: r = json.loads(line)
        except ValueError: continue
        rel = r.get("file", "")
        m = re.fullmatch(r"ckpt/ppo_(\d+)_steps\.zip", rel)
        if m and (rd / rel).is_file() and (rd / rel.replace(".zip", ".resume.pkl")).is_file():
            step = int(m.group(1))
            if best is None or step > best[0]:
                best = (step, str(rd / rel))
if best is None:
    raise SystemExit(1)
print(best[1])
PYEOF
}

if [ "$MODE" = smoke ]; then
  RUN="smoke_${ARM}"; STEPS=16384; LOG_INT=1; LOG_EXT=".log"; SEEDS=${SEEDS%% *}
  L="logs/${B}_smoke"; mkdir -p "$L"
elif [ "$MODE" = resume ]; then
  RUN="v3_${ARM}"; LOG_INT=10; LOG_EXT=".resume.log"
  L="logs/$B"; mkdir -p "$L"
else
  RUN="v3_${ARM}"; LOG_INT=10; LOG_EXT=".log"
  L="logs/$B"; mkdir -p "$L"
fi

if [ "$MODE" != smoke ] && [ -f "$L/guard.STOPPED" ]; then
  if [ "${ALLOW_GUARD_RECOVERY:-0}" = "1" ]; then
    ARCH="$L/guard.STOPPED.recovered.$(date -u +%Y%m%dT%H%M%SZ)"
    mv "$L/guard.STOPPED" "$ARCH"
    echo "$(date -u +%FT%TZ) GUARD_RECOVERY_ARCHIVED $ARCH (ALLOW_GUARD_RECOVERY=1)" | tee -a logs/supervisor.log
  else
    echo "REFUSING TO LAUNCH $B: $L/guard.STOPPED exists ($(cat "$L/guard.STOPPED")). Set ALLOW_GUARD_RECOVERY=1 after explicit recovery amendment." >&2
    exit 5
  fi
fi

# Enforce approved compute window:
# - Morning of 2026-12-27 ONLY: through 11:30 SGT (--stop-at 11:15 SGT = 08:45 IST).
# - All other dates: standard 23:00-08:00 SGT (--stop-at 07:45 SGT = 05:15 IST).
STOP_AT_ARGS=()
if [ "$MODE" != smoke ] && [ "${ALLOW_DAYTIME_OVERRIDE:-0}" != "1" ]; then
  SGT_HM=$((10#$(TZ=Asia/Singapore date +%H%M)))
  if is_ext_morning; then
    if [ "$SGT_HM" -ge 1115 ]; then
      echo "REFUSING TO LAUNCH $B outside approved 2026-12-27 extended window (< 11:15 SGT, now SGT $(TZ=Asia/Singapore date +%H:%M))" >&2
      exit 98
    fi
    STOP_LOCAL=$("$PY" -c 'from datetime import datetime; from zoneinfo import ZoneInfo; sgt=ZoneInfo("Asia/Singapore"); t=datetime.now(sgt).replace(hour=11, minute=15, second=0, microsecond=0); print(t.astimezone().strftime("%H:%M"))')
  else
    if [ "$SGT_HM" -ge 745 ] && [ "$SGT_HM" -lt 2300 ]; then
      echo "REFUSING TO LAUNCH $B outside approved 23:00-07:44 SGT launch window (now SGT $(TZ=Asia/Singapore date +%H:%M))" >&2
      exit 98
    fi
    STOP_LOCAL=$("$PY" -c 'from datetime import datetime; from zoneinfo import ZoneInfo; sgt=ZoneInfo("Asia/Singapore"); t=datetime.now(sgt).replace(hour=7, minute=45, second=0, microsecond=0); print(t.astimezone().strftime("%H:%M"))')
  fi
  STOP_AT_ARGS=(--stop-at "$STOP_LOCAL")
fi

if [ "$MODE" = resume ]; then
  for K in $SEEDS; do
    if [ -s "$L/${RUN}_s$K${LOG_EXT}" ]; then
      LOG_EXT=".resume.$(date -u +%Y%m%dT%H%M%SZ).log"
      break
    fi
  done
  for K in $SEEDS; do
    [ -d "runs/jackdaw_1.3.0/${RUN}_s$K" ] || { echo "missing run dir for resume: ${RUN}_s$K" >&2; exit 2; }
    if [ ! -f "runs/jackdaw_1.3.0/${RUN}_s$K/final.zip" ]; then
      latest_resume_ckpt "runs/jackdaw_1.3.0/${RUN}_s$K" >/dev/null || { echo "missing ckpt for ${RUN}_s$K" >&2; exit 2; }
    fi
  done
elif [ "$MODE" != smoke ]; then
  for K in $SEEDS; do
    if [ -e "runs/jackdaw_1.3.0/${RUN}_s$K" ] || [ -s "$L/${RUN}_s$K.log" ]; then
      echo "REFUSING TO OVERWRITE EXISTING RUN OR LOG FOR ${RUN}_s$K (clean or resume explicitly)" >&2
      exit 4
    fi
  done
fi

BATT=$(pmset -g batt | tr '\n' ' ')
echo "$(date -u +%FT%TZ) LAUNCH mode=$MODE $RUN seeds=[$SEEDS] steps=$STEPS log_interval=$LOG_INT log_ext=$LOG_EXT stop_at=[${STOP_AT_ARGS[*]:-none}] extra=[$EXTRA] head=$(git rev-parse --short HEAD) PYTHONPATH=$PYTHONPATH env=$(env | grep '^BALATRO_' | sort | tr '\n' ' ') pmset: $BATT" | tee -a logs/supervisor.log

recipe_args() {
  local K=$1
  local ckpt
  local RES_ARGS=()
  if [ "$MODE" = resume ]; then
    ckpt=$(latest_resume_ckpt "runs/jackdaw_1.3.0/${RUN}_s$K") || return 1
    RES_ARGS=(--resume "$ckpt")
  fi
  printf '%s\n' --policy v3 --obs-version v3 --reward v3 --native \
    --discard-menu --shop-actions --actions 2304 \
    --max-steps 1000 --shop-visit-cap 30 \
    --timesteps "$STEPS" --n-envs 8 --n-steps 1024 --batch-size 2048 --n-epochs 5 \
    --lr 0.0003 --lr-schedule linear --lr-final 3e-05 \
    --gamma 0.99 --gae-lambda 0.95 --norm-reward \
    --seed-in-prefix --torch-threads 2 --native-threads 3 --log-interval "$LOG_INT" \
    --keep-ckpt 2 \
    ${STOP_AT_ARGS[@]+"${STOP_AT_ARGS[@]}"} \
    ${RES_ARGS[@]+"${RES_ARGS[@]}"} \
    $EXTRA \
    --seed "$K" --run-name "${RUN}_s$K"
}

pids=""
for K in $SEEDS; do
  if [ "$MODE" = resume ] && [ -f "runs/jackdaw_1.3.0/${RUN}_s$K/final.zip" ]; then
    echo "$(date -u +%FT%TZ) SKIP_RESUME ${RUN}_s$K (final.zip already exists)" | tee -a logs/supervisor.log
    continue
  fi
  ARGS_STR=$(recipe_args "$K") || { echo "$(date -u +%FT%TZ) ERROR recipe_args failed for ${RUN}_s$K" | tee -a logs/supervisor.log >&2; exit 2; }
  [ -n "$ARGS_STR" ] || { echo "$(date -u +%FT%TZ) ERROR empty recipe_args for ${RUN}_s$K" | tee -a logs/supervisor.log >&2; exit 2; }
  ARGS=()
  while IFS= read -r a; do [ -n "$a" ] && ARGS+=("$a"); done <<< "$ARGS_STR"
  [ "${#ARGS[@]}" -gt 0 ] || { echo "$(date -u +%FT%TZ) ERROR zero parsed args for ${RUN}_s$K" | tee -a logs/supervisor.log >&2; exit 2; }
  caffeinate -i "$PY" scripts/train_ppo_baseline.py "${ARGS[@]}" > "$L/${RUN}_s$K${LOG_EXT}" 2>&1 &
  pids="$pids $!"
  sleep 0.4
done
echo "$(date -u +%FT%TZ) PIDs:$pids" | tee -a logs/supervisor.log
gp=""
if [ "$MODE" != smoke ] && [ -n "$pids" ]; then
  bash "$J/guard.sh" "$B" "$RUN" "$SEEDS" "$LOG_EXT" > "$L/guard.out" 2>&1 &
  gp=$!
  echo "$(date -u +%FT%TZ) Guard PID: $gp" | tee -a logs/supervisor.log
fi
rcs=""; bad=0
for p in $pids; do rc=0; wait "$p" || rc=$?; rcs="$rcs $rc"; [ "$rc" -eq 0 ] || bad=1; done
echo "$(date -u +%FT%TZ) EXITS $RUN:$rcs" | tee -a logs/supervisor.log
[ -n "$gp" ] && kill "$gp" 2>/dev/null
[ -f "$L/guard.STOPPED" ] && exit 1
[ "$bad" -eq 0 ] || exit 1
paused_window=0
for K in $SEEDS; do
  if [ ! -f "runs/jackdaw_1.3.0/${RUN}_s$K/final.zip" ]; then
    if grep -q -- "--stop-at .*stopped at the update boundary" "$L/${RUN}_s$K${LOG_EXT}" 2>/dev/null; then
      paused_window=1
    else
      exit 3
    fi
  fi
done
[ "$paused_window" -eq 1 ] && exit 10
exit 0
