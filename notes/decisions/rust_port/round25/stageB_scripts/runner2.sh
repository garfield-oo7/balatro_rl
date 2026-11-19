#!/bin/bash
# shop25 Stage B chunk runner with a power gate (Mac; A2). Usage: runner2.sh PY WORKERS QUEUE
# Same queue format and chunk command as runner.sh. Differences:
# - one dispatcher: lock dir logs/runner2.lock (refuses if a live runner2 holds it, or runner.sh is running).
# - launch gate: ONE `pmset -g batt` sample decides and is logged; launch only if it says AC Power or a valid
#   logs/PERMIT_BATTERY exists (line 1: expiry epoch; line 2: the owner's words and time), and the power guard is ready
#   (logs/guard.alive touched within 45 s, logs/guard.state = running). Otherwise hold, recheck every 15 s.
# - each panel runs in its own process group (setpgid before exec); its pgid is in logs/chunk.pgid for the guard.
# - empty queue: idle (state idle) until chunks are appended, or exit when logs/QUEUE_FINAL exists.
# - stop file logs/STOP_runner2, checked before and at the dispatch decision.
# Test hooks (dry test only): SHOP25_J (job folder), SHOP25_POWER_CMD (power reader), SHOP25_PANEL (panel script).
PY=$1; W=$2; Q=$3
J=${SHOP25_J:-~/personal_projects/balatro_rl/jobs/shop25}; L=$J/logs; STOP=$L/STOP_runner2
PANEL=${SHOP25_PANEL:-scripts/rust_shop_panel.py}
log() { echo "$(date -u +%FT%TZ) $*"; }
state() { echo "$1" > $L/runner2.state; }
[ -z "${SHOP25_J:-}" ] && pgrep -f "logs/runner\.sh" >/dev/null && { log "runner.sh still running: refusing"; exit 1; }
if ! mkdir $L/runner2.lock 2>/dev/null; then
  o=$(cat $L/runner2.lock/pid 2>/dev/null)
  [ -n "$o" ] && kill -0 "$o" 2>/dev/null && { log "runner2 $o holds the lock: refusing"; exit 1; }
  log "stale lock (pid ${o:-none}): taking it"
fi
echo $$ > $L/runner2.lock/pid
trap 'rm -rf $L/runner2.lock; state exited' EXIT
power() { ${SHOP25_POWER_CMD:-pmset -g batt} 2>/dev/null | head -1; }
permit() { [ -e $L/PERMIT_BATTERY ] && [ "$(date +%s)" -lt "$(head -1 $L/PERMIT_BATTERY)" ] 2>/dev/null; }
guard_ok() { [ -e $L/guard.alive ] && [ $(( $(date +%s) - $(stat -f %m $L/guard.alive) )) -le 45 ] && [ "$(cat $L/guard.state 2>/dev/null)" = running ]; }
cd $J/run || exit 1
$PY scripts/machine.py
st=""
while true; do
  [ -e "$STOP" ] && { log "STOP file: exiting"; exit 0; }
  line=$(while IFS=$'\t' read -r c s n o; do [ -z "$c" ] && continue; [ "${c:0:1}" = "#" ] && continue
         if [ ! -e "$J/$o" ]; then echo "$c $s $n $o"; break; fi
         done < "$Q")
  if [ -z "$line" ]; then
    [ -e $L/QUEUE_FINAL ] && { log "queue empty and QUEUE_FINAL: exiting"; state done; trap 'rm -rf $L/runner2.lock' EXIT; exit 0; }
    [ "$st" != idle ] && log "queue empty: idle until chunks are appended"; st=idle; state idle; sleep 30; continue
  fi
  p=$(power); why=""; ok=0
  case "$p" in *"AC Power"*) ok=1;; esac
  [ $ok = 0 ] && permit && { ok=1; why="; PERMIT_BATTERY $(sed -n 2p $L/PERMIT_BATTERY)"; }
  guard_ok || { ok=0; why="$why; guard not ready"; }
  if [ $ok = 0 ]; then
    [ "$st" != hold ] && log "HOLD: ${p:-no power reading}$why"; st=hold; state hold; sleep 15; continue
  fi
  [ -e "$STOP" ] && { log "STOP file: exiting"; exit 0; }
  read -r c s n o <<< "$line"
  log "chunk $c start $s n $n out $o power: $p$why"; st=running; state running
  $PY -c 'import os, sys; os.setpgid(0, 0); os.execv(sys.argv[1], sys.argv[1:])' $PY $PANEL \
    --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 --arms LH2RAOa4 LH2RRAOa4 \
    --seeds "$n" --seed-offset "$s" --workers "$W" --chunks 10 --out "$J/$o" --fresh --shop25-production B \
    > "$L/chunk_$c.log" 2>&1 &
  pid=$!; echo $pid > $L/chunk.pgid
  wait $pid; rc=$?
  rm -f $L/chunk.pgid
  if [ $rc = 0 ]; then touch "$J/$o/DONE"; else mkdir -p "$J/$o"; touch "$J/$o/FAILED"; fi
  log "chunk $c ended rc $rc: $(ls $J/$o | tr '\n' ' ')"
done
