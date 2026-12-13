#!/bin/bash
# Day-1 guard (13 Dec): enforce the stop rules on the three resumed copies; exit when no copy is left.
# Every 30 s: 5 s peak RSS > 8 GB (rss_samples.tsv), battery < 20% on battery power.
# Every 5 min (heartbeat, hb.sh line -> logs/v3a_heartbeats.tsv): point RSS > 6.5 GB at 2 heartbeats in a row,
# swap growing across 3 heartbeats, memory_pressure free < 15%, jobs/v3a > 8 GB, ref_overflow_total or subsampled_total != 0.
# On a rule: kill -TERM each copy's process group (newest checkpoint + .resume.pkl stay), status -> logs/v3a_guard.status.
J=~/personal_projects/balatro_rl/jobs/v3a; cd $J/run
st=logs/v3a_guard.status; echo "running $(date -u +%FT%TZ)" > $st
pgids() { for p in $(pgrep -f "run-name v3_0_myopic_[s]"); do ps -o pgid= -p $p; done | sort -u; }
stop() { echo "STOP $(date -u +%FT%TZ): $1" >> logs/v3a_guard.log; for g in $(pgids); do kill -TERM -$g; done; echo "STOPPED $(date -u +%FT%TZ): $1" > $st; exit 0; }
over=0; i=0; sw=(); 
while :; do
  pgrep -f "run-name v3_0_myopic_[s]" >/dev/null || { echo "DONE $(date -u +%FT%TZ)" > $st; exit 0; }
  now=$(date +%s)
  pk=$(awk -v t=$now '$1>=t-35 && $3>m {m=$3} END{print m+0}' logs/rss_samples.tsv)
  [ "$pk" -gt 8388608 ] && stop "5 s RSS sample ${pk} KB > 8 GB"
  b=$(pmset -g batt); if echo "$b" | grep -q "Battery Power"; then pct=$(echo "$b" | grep -o '[0-9]*%' | tr -d %); [ "$pct" -lt 20 ] && stop "battery ${pct}% on battery power"; fi
  if [ $((i % 10)) -eq 0 ]; then
    line=$(bash $J/hb.sh); echo "$line	batt=$(echo "$b" | grep -o '[0-9]*%; [a-z]*')" >> logs/v3a_heartbeats.tsv
    mx=0; for p in $(pgrep -f "run-name v3_0_myopic_[s]"); do ps -o comm= -p $p | grep -q python && { r=$(ps -o rss= -p $p); [ $r -gt $mx ] && mx=$r; }; done
    if [ $mx -gt 6815744 ]; then over=$((over+1)); else over=0; fi
    [ $over -ge 2 ] && stop "point RSS ${mx} KB > 6.5 GB at 2 heartbeats"
    s=$(sysctl -n vm.swapusage | awk '{gsub(/M/,"",$6); print int($6)}'); sw+=($s); n=${#sw[@]}
    [ $n -ge 4 ] && [ ${sw[n-1]} -gt ${sw[n-2]} ] && [ ${sw[n-2]} -gt ${sw[n-3]} ] && [ ${sw[n-3]} -gt ${sw[n-4]} ] && stop "swap grew across 3 heartbeats: ${sw[*]: -4}"
    fr=$(memory_pressure | awk '/free percentage/{gsub(/%/,"",$NF); print $NF}'); [ "$fr" -lt 15 ] && stop "memory free ${fr}% < 15%"
    dk=$(du -sk $J | cut -f1); [ $dk -gt 8388608 ] && stop "jobs/v3 ${dk} KB > 8 GB"
    echo "$line" | grep -oE "s[123]:[0-9.]*,[0-9.]*," | grep -qE "[:,][0-9.]*[1-9]" && stop "nonzero ref_overflow/subsampled total: $line"
  fi
  i=$((i+1)); sleep 30
done
