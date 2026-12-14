#!/bin/bash
# Every 5 s: epoch, pid, RSS KB and run name of each python training copy -> run/logs/rss_samples.tsv; exits when no copy is left.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
cd "$J/run"
while :; do
  pids=$(for p in $(pgrep -f "run-name ${RUN}_[s]"); do ps -o comm= -p $p | grep -q python && echo $p; done | tr '\n' ',' | sed 's/,$//')
  [ -z "$pids" ] && { pgrep -f "run-name ${RUN}_[s]" >/dev/null || exit 0; sleep 5; continue; }
  t=$(date +%s); ps -o pid=,rss=,command= -p $pids | awk -v t=$t '{for(i=3;i<=NF;i++) if($i=="--run-name") n=$(i+1); print t"\t"$1"\t"$2"\t"n}' >> logs/rss_samples.tsv
  sleep 5
done
