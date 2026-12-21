#!/bin/bash
# Live safety guard for one batch of the SiLU confirmation night; act_jm_sweep/launchers/guard.sh with the run name and
# seeds passed in, plus the canary's fidget stop. STAGED (prereg: notes/decisions/v3/silu_confirm/prereg.md).
# usage: guard.sh BATCH RUN "SEEDS". Stops only this batch (the chain then moves to the next one).
# Canary only (BATCH canary_*): a copy past 3M real steps whose move/substep_share is above 0.50 stops the batch
# (the joker-move fidgeting is back; under Fix A, jm_tanh s2 was at 0.63 by 7.8M).
# Every 30 s: any copy RSS > 8 GB; a copy that exited early (crash); battery < 20% on battery power.
# Every 5 min: point RSS > 6.5 GB twice in a row, swap growth across 3 heartbeats, memory_pressure free < 15%,
# this batch's runs + logs > 16 GB, ref_overflow/subsampled != 0, a non-finite (nan/inf; explained_variance exempt)
# SB3 metric row in any live copy's log, or a live copy with no step progress across 2 heartbeats (10 min).
B=$1; RUN=$2; SEEDS=$3
J="/Users/garfield007/personal_projects/balatro_rl/jobs/v3_silu_confirm"
COPY="run-name ${RUN}_s($(echo $SEEDS | tr ' ' '|'))( |$)"   # this batch's copies only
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
  for k in $SEEDS; do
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
  for k in $SEEDS; do   # a copy that died early (no process, no final.zip, no --stop-at line) stops the batch now
    pgrep -f "run-name ${RUN}_s$k( |$)" >/dev/null && continue
    ls runs/jackdaw_*/${RUN}_s$k/final.zip >/dev/null 2>&1 && continue
    grep -q -- "--stop-at .*stopped at the update boundary" "$L/${RUN}_s$k.log" 2>/dev/null && continue
    stop "s$k exited early: $(grep -E 'Error|Traceback|nan|inf' "$L/${RUN}_s$k.log" 2>/dev/null | tail -2 | tr -s ' ' | tr '\n' ' ')"
  done
  case "$B" in canary_*)
    for k in $SEEDS; do
      f="$L/${RUN}_s$k.log"
      [ -f "$f" ] || continue
      read -r ts sh <<< "$(tail -n 400 "$f" | awk '/total_timesteps/{t=$4} /substep_share/{s=$4} END{print t+0, s+0}')"
      awk -v t="$ts" -v s="$sh" 'BEGIN{exit !(t > 3000000 && s > 0.5)}' && stop "canary s$k substep_share $sh at $ts real steps (> 0.50 past 3M)"
    done ;;
  esac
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
    dirs=(); for k in $SEEDS; do dirs+=(runs/jackdaw_*/${RUN}_s$k); done   # this batch only (the other batch shares RUN)
    dk=$(du -skc "${dirs[@]}" "$L" 2>/dev/null | tail -1 | cut -f1)
    [ "${dk:-0}" -gt "$DISK_KB_MAX" ] && stop "batch $B ${dk} KB > $DISK_KB_MAX KB"
    for k in $SEEDS; do
      f="$L/${RUN}_s$k.log"
      [ -f "$f" ] || continue
      bad_ov=$(tail -n 200 "$f" | grep -E 'ref_overflow_total|subsampled_total' | tail -n 4 | grep -E '\|[[:space:]]+[1-9]' | head -1 || true)
      [ -n "$bad_ov" ] && stop "nonzero ref_overflow/subsampled in s$k: $bad_ov"
    done
    nf=$(nonfinite); [ -n "$nf" ] && stop "non-finite training metric: $nf"
    steps=""
    for k in $SEEDS; do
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
