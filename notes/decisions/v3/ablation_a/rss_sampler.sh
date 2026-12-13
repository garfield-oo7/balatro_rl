#!/bin/bash
# Every 5 s: epoch, pid, rss KB of each python training copy -> run/logs/rss_samples.tsv (exits when no copy is left).
cd ~/personal_projects/balatro_rl/jobs/v3a/run
while :; do
  pids=$(for p in $(pgrep -f "run-name v3_0_myopic_[s]"); do ps -o comm= -p $p | grep -q python && echo $p; done | tr '\n' ',' | sed 's/,$//')
  [ -z "$pids" ] && exit 0
  t=$(date +%s); ps -o pid=,rss=,command= -p $pids | awk -v t=$t '{for(i=3;i<=NF;i++) if($i=="--run-name") n=$(i+1); print t"\t"$1"\t"$2"\t"n}' >> logs/rss_samples.tsv
  sleep 5
done
