#!/bin/bash
# Live safety guard for one v3-act-jm-sweep batch (v3_actjm_<BATCH>_s1/s2/s3); from jobs/v3noao100m_na/guard.sh.
# usage: guard.sh BATCH. Stops only this batch (the chain then moves to the next one).
# Every 30 s: any copy RSS > 8 GB; a copy that exited early (crash); battery < 20% on battery power.
# Every 5 min: point RSS > 6.5 GB twice in a row, swap growth across 3 heartbeats, memory_pressure free < 15%,
# this batch's runs + logs > 16 GB, ref_overflow/subsampled != 0, a non-finite (nan/inf; explained_variance exempt)
# SB3 metric row in any live copy's log, or a live copy with no step progress across 2 heartbeats (10 min).
B=$1
J="/Users/garfield007/personal_projects/balatro_rl/jobs/v3_act_jm_sweep"
RUN="v3_actjm_$B"
COPY="run-name ${RUN}_s[123]( |$)"
DISK_KB_MAX=16777216
cd "$J/run" || exit 1
L="logs/$B"; mkdir -p "$L"
st="$L/guard.status"
echo "running $(date -u +%FT%TZ)" > "$st"
stop() {
  echo "STOPPED $(date -u +%FT%TZ): $1" > "$L/guard.STOPPED"
  echo "STOPPED $(date -u +%FT%TZ): $1" > "$st"
  echo "STOP $(date -u +%FT%TZ): $1" >> "$L/guard.log"
  for p in $(pgrep -f "$COPY"); do kill -TERM "$p" 2>/dev/null; done
  sleep 10
  for p in $(pgrep -f "$COPY"); do kill -KILL "$p" 2>/dev/null; done
  exit 0
}
nonfinite() {
  for k in 1 2 3; do
    pgrep -f "run-name ${RUN}_s$k( |$)" >/dev/null || continue
    f="$L/${RUN}_s$k.log"
    [ -f "$f" ] || continue
    tail -n 2000 "$f" | grep -iE '^\|[[:space:]]+[A-Za-z0-9_./-]+[[:space:]]+\|[[:space:]]+[-+]?(nan|inf)[[:space:]]+\|' \
      | grep -v explained_variance | head -1 | tr -s ' ' | sed "s|^|s$k |"
  done | head -1
}
over=0; i=0; sw=(); last=(); stall=()
sleep 15
while :; do
  pgrep -f "$COPY" >/dev/null || { echo "DONE $(date -u +%FT%TZ)" > "$st"; exit 0; }
  mx=0
  for p in $(pgrep -f "$COPY"); do
    r=$(ps -o rss= -p "$p" 2>/dev/null | tr -d ' ')
    [ "${r:-0}" -gt "$mx" ] && mx="$r"
  done
  [ "$mx" -gt 8388608 ] && stop "RSS ${mx} KB > 8 GB"
  for k in 1 2 3; do   # a copy that died early (no process, no final.zip, no --stop-at line) stops the batch now
    pgrep -f "run-name ${RUN}_s$k( |$)" >/dev/null && continue
    ls runs/jackdaw_*/${RUN}_s$k/final.zip >/dev/null 2>&1 && continue
    grep -q -- "--stop-at .*stopped at the update boundary" "$L/${RUN}_s$k.log" 2>/dev/null && continue
    stop "s$k exited early: $(grep -E 'Error|Traceback|nan|inf' "$L/${RUN}_s$k.log" 2>/dev/null | tail -2 | tr -s ' ' | tr '\n' ' ')"
  done
  b=$(pmset -g batt)
  if echo "$b" | grep -q "Battery Power"; then
    pct=$(echo "$b" | grep -o '[0-9]*%' | tr -d %)
    [ "${pct:-100}" -lt 20 ] && stop "battery ${pct}% on battery power"
  fi
  if [ $((i % 10)) -eq 0 ]; then
    if [ "$mx" -gt 6815744 ]; then over=$((over+1)); else over=0; fi
    [ "$over" -ge 2 ] && stop "point RSS ${mx} KB > 6.5 GB at 2 heartbeats"
    s=$(sysctl -n vm.swapusage | awk '{gsub(/M/,"",$6); print int($6)}'); sw+=($s); n=${#sw[@]}
    [ "$n" -ge 4 ] && [ "${sw[n-1]}" -gt "${sw[n-2]}" ] && [ "${sw[n-2]}" -gt "${sw[n-3]}" ] && [ "${sw[n-3]}" -gt "${sw[n-4]}" ] && stop "swap grew across 3 heartbeats: ${sw[*]: -4}"
    fr=$(memory_pressure | awk '/free percentage/{gsub(/%/,"",$NF); print $NF}')
    [ "${fr:-100}" -lt 15 ] && stop "memory free ${fr}% < 15%"
    dk=$(du -skc runs/jackdaw_*/${RUN}_s? "$L" 2>/dev/null | tail -1 | cut -f1)
    [ "${dk:-0}" -gt "$DISK_KB_MAX" ] && stop "batch $B ${dk} KB > $DISK_KB_MAX KB"
    for k in 1 2 3; do
      f="$L/${RUN}_s$k.log"
      [ -f "$f" ] || continue
      bad_ov=$(tail -n 200 "$f" | grep -E 'ref_overflow_total|subsampled_total' | tail -n 4 | grep -E '\|[[:space:]]+[1-9]' | head -1 || true)
      [ -n "$bad_ov" ] && stop "nonzero ref_overflow/subsampled in s$k: $bad_ov"
    done
    nf=$(nonfinite); [ -n "$nf" ] && stop "non-finite training metric: $nf"
    steps=""
    for k in 1 2 3; do
      st_k=$(tail -n 120 "$L/${RUN}_s$k.log" 2>/dev/null | awk '/total_timesteps/{v=$4} END{print v+0}')
      steps="$steps s$k=${st_k}"
      if pgrep -f "run-name ${RUN}_s$k( |$)" >/dev/null && [ "${st_k:-0}" -gt 0 ]; then
        if [ "${st_k}" = "${last[$k]:-x}" ]; then stall[$k]=$(( ${stall[$k]:-0} + 1 )); else stall[$k]=0; fi
        last[$k]=$st_k
        [ "${stall[$k]}" -ge 2 ] && stop "s$k stalled at ${st_k} steps across 2 heartbeats"
      fi
    done
    echo "$(date -u +%FT%TZ) rss_max_kb=$mx disk_kb=$dk swap_mb=$s free_pct=$fr$steps" >> "$L/heartbeats.tsv"
  fi
  i=$((i+1)); sleep 30
done
