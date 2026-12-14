#!/bin/bash
# One heartbeat line: utc, steps and last steps/s window per copy, RSS MB per copy, swap MB, memory free %, jobs/v3a2 KB,
# and per copy the ref_overflow, subsampled and dead-end totals.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
cd "$J/run"
v() { local f; f=$(ls -t logs/${RUN}_s$2.*.log 2>/dev/null | head -1); [ -n "$f" ] && grep -E "^\|    $1 +\|" $f | tail -1 | awk -F'|' '{gsub(/ /,"",$3); print $3}'; }
s=""; for K in $SEEDS; do s="$s s$K=$(v total_timesteps $K)@$(v steps_per_second_window $K)"; done
r=""; for p in $(pgrep -f "run-name ${RUN}_[s]"); do ps -o comm= -p $p | grep -q python && r="$r $(ps -o rss= -p $p | awk '{printf "%d", $1/1024}')"; done
sw=$(sysctl -n vm.swapusage | awk '{gsub(/M/,"",$6); print $6}')
fr=$(memory_pressure | awk '/free percentage/{gsub(/%/,"",$NF); print $NF}')
t=""; for K in $SEEDS; do t="$t s$K:$(v ref_overflow_total $K),$(v subsampled_total $K),$(v dead_ends $K)"; done
echo -e "$(date -u +%FT%TZ)\t$s\trss_mb:$r\tswap_mb=$sw\tfree=$fr%\tjobs_v3a2_kb=$(du -sk "$J" | cut -f1)\ttot(ovf,sub,dead)$t"
