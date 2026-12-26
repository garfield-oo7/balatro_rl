#!/bin/bash
# Live safety guard + selling-collapse + combined move-fidget monitor for v3_synergy_stack.
# Prereg: notes/decisions/v3/synergy_stack/prereg.md.
# usage: guard.sh BATCH RUN "SEEDS" [LOG_EXT].
B=$1; RUN=$2; SEEDS=$3; LOG_EXT=${4:-.log}
J="/Users/garfield007/personal_projects/balatro_rl/jobs/v3_synergy_stack_v2"
COPY="run-name ${RUN}_s($(echo $SEEDS | tr ' ' '|'))( |$)"
DISK_KB_MAX=33554432 # 32 GiB for 3x200M (~18 GB expected)
cd "$J/run" || exit 1
L="logs/$B"; mkdir -p "$L"
st="$L/guard.status"
echo "running $(date -u +%FT%TZ)" > "$st"

is_ext_morning() {
  local d hm
  d=$(TZ=Asia/Singapore date +%Y-%m-%d)
  hm=$((10#$(TZ=Asia/Singapore date +%H%M)))
  [ "$d" = "2026-12-27" ] && [ "$hm" -lt 1200 ]
}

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
    f="$L/${RUN}_s$k${LOG_EXT}"
    [ -f "$f" ] || continue
    tail -n 2000 "$f" | grep -iE '^\|[[:space:]]+[A-Za-z0-9_./-]+[[:space:]]+\|[[:space:]]+[-+]?(nan|inf)[[:space:]]+\|' \
      | grep -v explained_variance | head -1 | tr -s ' ' | sed "s|^|s$k |"
  done | head -1
}
over=0; i=0; sw=(); last=(); stall=(); fidget=(); sell_alarm=()
sleep 15
while :; do
  pgrep -f "$COPY" >/dev/null || { echo "DONE $(date -u +%FT%TZ)" > "$st"; exit 0; }
  mx=0
  for p in $(pgrep -f "$COPY"); do
    r=$(ps -o rss= -p "$p" 2>/dev/null | tr -d ' ')
    [ "${r:-0}" -gt "$mx" ] && mx="$r"
  done
  [ "$mx" -gt 8388608 ] && stop "RSS ${mx} KB > 8 GB"
  for k in $SEEDS; do
    pgrep -f "run-name ${RUN}_s$k( |$)" >/dev/null && continue
    ls runs/jackdaw_*/${RUN}_s$k/final.zip >/dev/null 2>&1 && continue
    grep -q -- "--stop-at .*stopped at the update boundary" "$L/${RUN}_s$k${LOG_EXT}" 2>/dev/null && continue
    stop "s$k exited early: $(grep -E 'Error|Traceback|nan|inf' "$L/${RUN}_s$k${LOG_EXT}" 2>/dev/null | tail -2 | tr -s ' ' | tr '\n' ' ')"
  done
  # Section-aware move + hand_move fidget check: stop if move/substep_share + hand_move/substep_share > 0.50 past 5M.
  for k in $SEEDS; do
    f="$L/${RUN}_s$k${LOG_EXT}"
    [ -f "$f" ] || continue
    read -r ts msh hsh <<< "$(tail -n 450 "$f" | awk '
      /^\| move\//{sec="move"; next}
      /^\| hand_move\//{sec="hmove"; next}
      /^\| [a-zA-Z0-9_]+\//{sec=""; next}
      /total_timesteps/{t=$4}
      sec=="move" && $2=="substep_share"{m=$4}
      sec=="hmove" && $2=="substep_share"{h=$4}
      END{print t+0, m+0, h+0}
    ')"
    if awk -v t="$ts" -v m="$msh" -v h="$hsh" 'BEGIN{exit !(t > 5000000 && (m + h) > 0.50)}'; then
      fidget[$k]=$(( ${fidget[$k]:-0} + 1 ))
      [ "${fidget[$k]}" -ge 3 ] && stop "s$k combined move+hand_move substep_share ($msh+$hsh) at $ts real steps (> 0.50 across 3 checks past 5M)"
    else
      fidget[$k]=0
    fi
  done
  b=$(pmset -g batt)
  if echo "$b" | grep -q "Battery Power"; then
    pct=$(echo "$b" | grep -o '[0-9]*%' | tr -d %)
    [ "${pct:-100}" -lt 20 ] && stop "battery ${pct}% on battery power"
  fi
  if [ "${ALLOW_DAYTIME_OVERRIDE:-0}" != "1" ]; then
    sgt_hm=$((10#$(TZ=Asia/Singapore date +%H%M)))
    if is_ext_morning; then
      if [ "$sgt_hm" -ge 1128 ]; then
        stop "approaching/outside approved 2026-12-27 extended window (cutoff trigger 11:28 SGT, hard limit 11:30 SGT, now SGT $(TZ=Asia/Singapore date +%H:%M:%S))"
      fi
    else
      if [ "$sgt_hm" -ge 758 ] && [ "$sgt_hm" -lt 2300 ]; then
        stop "approaching/outside approved 23:00-08:00 SGT compute window (cutoff trigger 07:58 SGT, now SGT $(TZ=Asia/Singapore date +%H:%M:%S))"
      fi
    fi
  fi
  if [ $((i % 10)) -eq 0 ]; then
    if [ "$mx" -gt 6815744 ]; then over=$((over+1)); else over=0; fi
    [ "$over" -ge 2 ] && stop "point RSS ${mx} KB > 6.5 GB at 2 heartbeats"
    fr=$(memory_pressure | awk '/free percentage/{gsub(/%/,"",$NF); print $NF}')
    [ "${fr:-100}" -lt 15 ] && stop "memory free ${fr}% < 15%"
    s=$(sysctl -n vm.swapusage | awk '{gsub(/M/,"",$6); print int($6)}'); sw+=($s); n=${#sw[@]}
    if [ "$n" -ge 4 ] && [ "${sw[n-1]}" -gt "${sw[n-2]}" ] && [ "${sw[n-2]}" -gt "${sw[n-3]}" ] && [ "${sw[n-3]}" -gt "${sw[n-4]}" ]; then
      if [ "${fr:-100}" -lt 25 ] || [ "$s" -gt 8192 ]; then
        stop "swap grew across 3 heartbeats under pressure (free=${fr}%, swap=${s}M): ${sw[*]: -4}"
      fi
    fi
    dirs=(); for k in $SEEDS; do dirs+=(runs/jackdaw_*/${RUN}_s$k); done
    dk=$(du -skc "${dirs[@]}" "$L" 2>/dev/null | tail -1 | cut -f1)
    [ "${dk:-0}" -gt "$DISK_KB_MAX" ] && stop "batch $B ${dk} KB > $DISK_KB_MAX KB"
    for k in $SEEDS; do
      f="$L/${RUN}_s$k${LOG_EXT}"
      [ -f "$f" ] || continue
      bad_ov=$(tail -n 250 "$f" | grep -E 'ref_overflow_total|subsampled_total|ref_overflow[[:space:]]+\|' | tail -n 6 | grep -E '\|[[:space:]]+[1-9]' | head -1 || true)
      [ -n "$bad_ov" ] && stop "nonzero ref_overflow/subsampled in s$k: $bad_ov"
    done
    nf=$(nonfinite); [ -n "$nf" ] && stop "non-finite training metric: $nf"
    steps=""; sells_str=""; msh_str=""; hsh_str=""
    for k in $SEEDS; do
      read -r st_k sg_k mk_k hk_k <<< "$(tail -n 250 "$L/${RUN}_s$k${LOG_EXT}" 2>/dev/null | awk '
        /^\| move\//{sec="move"; next}
        /^\| hand_move\//{sec="hmove"; next}
        /^\| [a-zA-Z0-9_]+\//{sec=""; next}
        /total_timesteps/{t=$4}
        /sells_per_game/{g=$4}
        sec=="move" && $2=="substep_share"{m=$4}
        sec=="hmove" && $2=="substep_share"{h=$4}
        END{print t+0, (g=="" ? "na" : g), (m=="" ? "na" : m), (h=="" ? "na" : h)}
      ')"
      steps="$steps s$k=${st_k}"
      sells_str="$sells_str s${k}_sell=${sg_k}"
      msh_str="$msh_str s${k}_msh=${mk_k}"
      hsh_str="$hsh_str s${k}_hsh=${hk_k}"
      if [ "$sg_k" != "na" ] && awk -v t="$st_k" -v g="$sg_k" 'BEGIN{exit !(t >= 5000000 && g < 1.0)}'; then
        if [ "${sell_alarm[$k]:-0}" -eq 0 ]; then
          echo "ALARM $(date -u +%FT%TZ): s$k balatro/sells_per_game=$sg_k < 1.0 at $st_k steps (stopped-selling monitor; run continues)" >> "$L/guard.log"
          sell_alarm[$k]=1
        fi
      else
        sell_alarm[$k]=0
      fi
      if pgrep -f "run-name ${RUN}_s$k( |$)" >/dev/null && [ "${st_k:-0}" -gt 0 ]; then
        if [ "${st_k}" = "${last[$k]:-x}" ]; then stall[$k]=$(( ${stall[$k]:-0} + 1 )); else stall[$k]=0; fi
        last[$k]=$st_k
        [ "${stall[$k]}" -ge 2 ] && stop "s$k stalled at ${st_k} steps across 2 heartbeats"
      fi
    done
    echo "$(date -u +%FT%TZ) rss_max_kb=$mx disk_kb=$dk swap_mb=$s free_pct=$fr$steps$sells_str$msh_str$hsh_str" >> "$L/heartbeats.tsv"
  fi
  i=$((i+1)); sleep 30
done
