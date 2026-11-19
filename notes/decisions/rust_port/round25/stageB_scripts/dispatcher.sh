#!/bin/bash
# shop25 Stage B Mac dispatcher (A2 r5). ONE process takes every power decision, launches chunks and pauses them, so
# the gate, the pause and the battery permission share one sequence of pmset samples. Usage: dispatcher.sh PY WORKERS QUEUE
# Every 10 s: one `pmset -g batt` sample decides `allowed`:
#   AC Power -> allowed; ends the current battery episode; retires any PERMIT_BATTERY (moved to permit_retired_<ts>).
#   otherwise -> a battery episode (id = its BATTERY event id); allowed only if logs/PERMIT_BATTERY names this episode
#   (line 1 expiry epoch, line 2 the owner's words and time, line 3 the episode id) and is not expired; a permission
#   for another episode, or expired, is moved to permit_rejected_<ts>.
# A running chunk (its own process group; the leader writes its pid to logs/chunk.pgid before exec) gets SIGSTOP on
# every pass while not allowed (late children caught; PAUSE CONFIRMED once every member shows T) and SIGCONT when
# allowed again. It is covered until its process group is empty, even after the leader exits. A new chunk starts only
# on an allowed sample, with no chunk group alive, the stop file absent; the launch line logs that sample.
# One dispatcher: only a successful `mkdir logs/dispatcher.lock` lets it run (no automatic stale-lock takeover; a
# leftover lock is cleared by hand after checking the holder and its chunk group are gone). Refuses while runner.sh
# runs. A watchdog (watchdog.sh) kills the chunk group if this dispatcher dies; the dispatcher restarts a dead watchdog.
# A FAILED chunk stops the dispatcher (no further launches). It refuses to start while an earlier chunk group is alive.
# Queue: as runner.sh (chunk start n out; first row whose out does not exist). Empty queue: idle, until QUEUE_FINAL is
# seen and a second scan after it is still empty. Stop file: logs/STOP_dispatcher (between chunks).
# Events: logs/power_events.log, append-only, sequential ids. Test hooks: SHOP25_J, SHOP25_POWER_CMD, SHOP25_PANEL.
PY=$1; W=$2; Q=$3
J=${SHOP25_J:-$HOME/personal_projects/balatro_rl/jobs/shop25}; L=$J/logs
PANEL=${SHOP25_PANEL:-scripts/rust_shop_panel.py}
log() { echo "$(date -u +%FT%TZ) $*"; }
ev() { EVN=$(( $(cat $L/power_events.log 2>/dev/null | wc -l) + 1 )); echo "$EVN $(date -u +%FT%TZ) $*" >> $L/power_events.log; }
power() { ${SHOP25_POWER_CMD:-pmset -g batt} 2>/dev/null | head -1; }
state() { echo "$1" > $L/dispatcher.state; }
mkdir $L/dispatcher.lock 2>/dev/null || { log "lock exists (holder $(cat $L/dispatcher.lock/pid 2>/dev/null)): refusing"; exit 1; }
echo $$ > $L/dispatcher.lock/pid
if [ -z "${SHOP25_J:-}" ] && pgrep -f "logs/runner\.sh" >/dev/null; then log "runner.sh still running: refusing"; rm -rf $L/dispatcher.lock; exit 1; fi
og=$(cat $L/chunk.pgid 2>/dev/null)
if [ -n "$og" ] && [ -n "$(pgrep -g $og 2>/dev/null)" ]; then
  log "a chunk group ($og) from an earlier dispatcher is still alive: refusing (Opus r2 C2; recover by hand)"; rm -rf $L/dispatcher.lock; exit 1; fi
cd $J/run || { rm -rf $L/dispatcher.lock; exit 1; }
$PY scripts/machine.py
rm -f $L/chunk.pgid $L/chunk.rc
WDP=""
HERE=$(cd "$(dirname "$0")" && pwd)
start_wd() { nohup bash $HERE/watchdog.sh $$ $J >> $L/watchdog.out 2>&1 & WDP=$!; }
members() { [ -n "$g" ] && pgrep -g $g 2>/dev/null | tr '\n' ' '; }
cleanup() {   # the watchdog stays if a chunk group is still alive (it then kills the group); the lock stays with it
  [ -z "$g" ] && [ -s $L/chunk.pgid ] && g=$(cat $L/chunk.pgid)
  if [ -z "$(members)" ]; then [ -n "$WDP" ] && kill $WDP 2>/dev/null; rm -rf $L/dispatcher.lock; fi
  case "$(cat $L/dispatcher.state 2>/dev/null)" in done|failed) ;; *) state exited;; esac; }
trap cleanup EXIT
start_wd
EP=0; c=""; g=""; paused=0; conf=0; acc=0; final_seen=0; st=""; done_at=0
ev "DISPATCHER START $(power)"
while true; do
  touch $L/dispatcher.alive
  kill -0 $WDP 2>/dev/null || { start_wd; ev "WATCHDOG (RE)STARTED pid $WDP"; }
  # ---- one power sample decides
  p=$(power); allowed=0; why=""
  case "$p" in
    *"AC Power"*) allowed=1
      [ $EP != 0 ] && { ev "AC: battery episode $EP ended: $p"; EP=0; acc=0; }
      [ -e $L/PERMIT_BATTERY ] && { mv $L/PERMIT_BATTERY $L/permit_retired_$(date +%s); ev "PERMIT RETIRED (AC seen)"; } ;;
    *) [ $EP = 0 ] && { ev "BATTERY ${p:-no power reading}"; EP=$EVN; acc=0; }
      if [ -e $L/PERMIT_BATTERY ]; then
        pe=$(sed -n 3p $L/PERMIT_BATTERY); ex=$(sed -n 1p $L/PERMIT_BATTERY)
        if [ "$pe" = "$EP" ] && [ "$(date +%s)" -lt "$ex" ] 2>/dev/null; then
          allowed=1; why="; PERMIT_BATTERY episode $EP: $(sed -n 2p $L/PERMIT_BATTERY)"
          [ $acc = 0 ] && { ev "PERMIT ACCEPTED for episode $EP: $(sed -n 2p $L/PERMIT_BATTERY)"; acc=1; }
        else
          mv $L/PERMIT_BATTERY $L/permit_rejected_$(date +%s); ev "PERMIT REJECTED (names episode ${pe:-none}, current $EP, expiry ${ex:-none})"; acc=0
        fi
      fi ;;
  esac
  # ---- a running chunk: learn its group, pause or resume, watch it end
  if [ -n "$c" ]; then
    [ -z "$g" ] && [ -s $L/chunk.pgid ] && g=$(cat $L/chunk.pgid)
    m=$(members)
    if [ $allowed = 0 ]; then
      if [ -n "$m" ]; then
        kill -STOP -- -$g 2>/dev/null; left=""
        for x in $m; do ps -o stat= -p $x 2>/dev/null | grep -q T || left="$left $x"; done
        [ -z "$left" ] && [ $conf = 0 ] && { conf=1; ev "PAUSE CONFIRMED: chunk $c, $(echo $m | wc -w | tr -d ' ') processes stopped (pgid $g)"; }
      elif [ -z "$g" ] && [ ! -e $L/chunk.rc ]; then ev "PAUSE PENDING: chunk $c group not yet known"; fi
      paused=1
    elif [ $paused = 1 ]; then
      [ -n "$m" ] && kill -CONT -- -$g 2>/dev/null
      ev "RESUMED: chunk $c: $p$why"; paused=0; conf=0
    fi
    if [ -e $L/chunk.rc ] && [ -z "$m" ]; then
      rc=$(cat $L/chunk.rc)
      if [ "$rc" = 0 ]; then touch "$J/$o/DONE"; else mkdir -p "$J/$o"; touch "$J/$o/FAILED"; fi
      log "chunk $c ended rc $rc: $(ls $J/$o | tr '\n' ' ')"
      rm -f $L/chunk.pgid $L/chunk.rc; c=""; g=""; paused=0; conf=0; done_at=0
      [ "$rc" != 0 ] && { log "chunk failed: dispatching stops (Opus r2 S6); the thread reconciles under A2 item 7"; state failed; exit 1; }
    elif [ -e $L/chunk.rc ] && [ -n "$m" ]; then
      [ $done_at = 0 ] && done_at=$(date +%s)
      if [ $allowed = 1 ] && [ $(( $(date +%s) - done_at )) -gt 120 ]; then
        ev "ORPHANS: chunk $c leader ended, killing leftover group members: $m"; kill -KILL -- -$g 2>/dev/null; fi
    fi
    sleep 10; continue
  fi
  # ---- no chunk running: dispatch
  [ $allowed = 0 ] && { [ "$st" != hold ] && log "HOLD: ${p:-no power reading}"; st=hold; state hold; sleep 10; continue; }
  [ -e $L/STOP_dispatcher ] && { log "STOP file: exiting"; exit 0; }
  line=$(while IFS=$'\t' read -r a s n out; do [ -z "$a" ] && continue; [ "${a:0:1}" = "#" ] && continue
         if [ ! -e "$J/$out" ]; then echo "$a $s $n $out"; break; fi
         done < "$Q")
  if [ -z "$line" ]; then
    if [ -e $L/QUEUE_FINAL ]; then
      [ $final_seen = 1 ] && { log "queue empty after QUEUE_FINAL: exiting"; state done; exit 0; }
      final_seen=1; sleep 2; continue
    fi
    [ "$st" != idle ] && log "queue empty: idle until chunks are appended"; st=idle; state idle; sleep 10; continue
  fi
  final_seen=0
  read -r c s n o <<< "$line"
  log "chunk $c start $s n $n out $o power: $p$why"; st=running; state running
  ( $PY -c 'import os, sys; os.setpgid(0, 0); open(sys.argv[1], "w").write(str(os.getpid())); os.execv(sys.argv[2], sys.argv[2:])' \
      $L/chunk.pgid $PY $PANEL --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 --arms LH2RAOa4 LH2RRAOa4 \
      --seeds "$n" --seed-offset "$s" --workers "$W" --chunks 10 --out "$J/$o" --fresh --shop25-production B \
      > "$L/chunk_$c.log" 2>&1; echo $? > $L/chunk.rc.tmp; mv $L/chunk.rc.tmp $L/chunk.rc ) &
  sleep 3
done
