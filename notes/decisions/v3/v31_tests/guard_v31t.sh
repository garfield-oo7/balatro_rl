#!/bin/bash
# Guard for the v3.1 test copies (../v31/guard_v31.sh with the two arms' names); exits when no copy is left. The swap rule watches
# the whole Mac (15 Dec: another project's Whisper job stopped A2): keep other heavy jobs off the Mac during the run.
# A stop also posts a macOS notification; the thread's watcher (logs/guard.STOPPED) tells the owner at once.
# Every 30 s: 5 s peak RSS > 8 GB (rss_samples.tsv), battery < 20% on battery power.
# Every 5 min (hb.sh line -> logs/heartbeats.tsv): point RSS > 6.5 GB at 2 heartbeats in a row, swap growing across
# 3 heartbeats, memory_pressure free < 15%, jobs/v31t > DISK_KB_MAX, ref_overflow_total or subsampled_total != 0.
# On a rule: logs/guard.STOPPED first (sticky: the supervisor launches nothing more, this guard refuses to start again,
# and install_run.sh refuses a new install until a human has read logs/guard.log and moved the file aside), then
# kill -TERM each copy's process group (the newest checkpoint and its .resume.pkl stay).
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
cd "$J/run"
[ -f logs/guard.STOPPED ] && exit 0
st=logs/guard.status; echo "running $(date -u +%FT%TZ)" > $st
me=$(ps -o pgid= -p $$ | tr -d ' ')   # never signal our own group (the supervisor's), even mid-launch
pgids() { for p in $(pgrep -f "$COPY"); do ps -o pgid= -p $p; done | tr -d ' ' | sort -u | grep -vx "$me"; }
stop() { echo "STOPPED $(date -u +%FT%TZ): $1" > logs/guard.STOPPED; echo "STOPPED $(date -u +%FT%TZ): $1" > $st
         echo "STOP $(date -u +%FT%TZ): $1" >> logs/guard.log; for g in $(pgids); do kill -TERM -- -$g; done
         osascript -e "display notification \"$1\" with title \"v3.1 tests guard STOPPED the run\"" >/dev/null 2>&1; exit 0; }
over=0; i=0; sw=()
while :; do
  pgrep -f "$COPY" >/dev/null || { echo "DONE $(date -u +%FT%TZ)" > $st; exit 0; }
  t=$(date +%s)
  pk=$(awk -v t=$t '$1>=t-35 && $3>m {m=$3} END{print m+0}' logs/rss_samples.tsv 2>/dev/null); pk=${pk:-0}
  [ "$pk" -gt 8388608 ] && stop "5 s RSS sample ${pk} KB > 8 GB"
  b=$(pmset -g batt); if echo "$b" | grep -q "Battery Power"; then pct=$(echo "$b" | grep -o '[0-9]*%' | tr -d %); [ "$pct" -lt 20 ] && stop "battery ${pct}% on battery power"; fi
  if [ $((i % 10)) -eq 0 ]; then
    line=$(bash "$here/hb.sh"); echo "$line	batt=$(echo "$b" | grep -o '[0-9]*%; [a-z]*')" >> logs/heartbeats.tsv
    mx=0; for p in $(pgrep -f "$COPY"); do ps -o comm= -p $p | grep -q python && { r=$(ps -o rss= -p $p); [ ${r:-0} -gt $mx ] && mx=$r; }; done
    if [ $mx -gt 6815744 ]; then over=$((over+1)); else over=0; fi
    [ $over -ge 2 ] && stop "point RSS ${mx} KB > 6.5 GB at 2 heartbeats"
    s=$(sysctl -n vm.swapusage | awk '{gsub(/M/,"",$6); print int($6)}'); sw+=($s); n=${#sw[@]}
    [ $n -ge 4 ] && [ ${sw[n-1]} -gt ${sw[n-2]} ] && [ ${sw[n-2]} -gt ${sw[n-3]} ] && [ ${sw[n-3]} -gt ${sw[n-4]} ] && stop "swap grew across 3 heartbeats: ${sw[*]: -4}"
    fr=$(memory_pressure | awk '/free percentage/{gsub(/%/,"",$NF); print $NF}'); [ "$fr" -lt 15 ] && stop "memory free ${fr}% < 15%"
    dk=$(du -sk "$J" | cut -f1); [ $dk -gt $DISK_KB_MAX ] && stop "jobs/v31t ${dk} KB > $DISK_KB_MAX KB"
    echo "$line" | grep -oE "s[123]:[0-9.]*,[0-9.]*," | grep -qE "[:,][0-9.]*[1-9]" && stop "nonzero ref_overflow/subsampled total: $line"
  fi
  i=$((i+1)); sleep 30
done
