#!/bin/bash
# One heartbeat line: utc, steps and last sps window per copy, rss MB per copy, swap used MB, memory free %, jobs/v3 KB.
cd ~/personal_projects/balatro_rl/jobs/v3a/run
v() { grep -E "^\|    $1 +\|" $(ls -t logs/v3_0_myopic_s$2*.log | head -1) | tail -1 | awk -F'|' '{gsub(/ /,"",$3); print $3}'; }
s=""; for K in 1 2 3; do s="$s s$K=$(v total_timesteps $K)@$(v steps_per_second_window $K)"; done
r=""; for p in $(pgrep -f "run-name v3_0_myopic_[s]"); do ps -o comm= -p $p | grep -q python && r="$r $(ps -o rss= -p $p | awk '{printf "%d", $1/1024}')"; done
sw=$(sysctl -n vm.swapusage | awk '{gsub(/M/,"",$6); print $6}')
fr=$(memory_pressure | awk '/free percentage/{gsub(/%/,"",$NF); print $NF}')
echo -e "$(date -u +%FT%TZ)\t$s\trss_mb:$r\tswap_mb=$sw\tfree=$fr%\tjobs_v3a_kb=$(du -sk .. | cut -f1)\ttot(ovf,sub,dead) s1:$(v ref_overflow_total 1),$(v subsampled_total 1),$(v dead_ends 1) s2:$(v ref_overflow_total 2),$(v subsampled_total 2),$(v dead_ends 2) s3:$(v ref_overflow_total 3),$(v subsampled_total 3),$(v dead_ends 3)"
