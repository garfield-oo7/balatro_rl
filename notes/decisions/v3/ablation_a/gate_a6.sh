#!/bin/bash
# Gate A6 readout: last logged values per copy; RSS max over 40 samples, 3 s apart (spans rollouts and updates); swap; disk.
cd ~/personal_projects/balatro_rl/jobs/v3a/run
for K in 1 2 3; do
  f=logs/v3_0_myopic_s$K.log
  echo "== s$K"
  for k in total_timesteps steps_per_second_window ref_overflow_total subsampled_total dead_ends ref_overflow subsampled forced_exits loss value_loss policy_gradient_loss entropy_loss approx_kl clip_fraction explained_variance ep_len_mean ep_rew_mean; do
    v=$(grep -E "^\|    $k +\|" $f | tail -1 | awk -F'|' '{gsub(/ /,"",$3); print $3}')
    n=$(grep -cE "^\|    $k +\|" $f)
    echo "  $k=$v (rows $n)"
  done
  echo "  window_sps_series: $(grep -E 'steps_per_second_window' $f | awk -F'|' '{gsub(/ /,"",$3); printf "%s ", $3}')"
  echo "  nan/inf lines: $(grep -cwE 'nan|NaN|inf' $f)  traceback: $(grep -c Traceback $f)"
done
sysctl vm.swapusage
pids=$(for p in $(pgrep -f "run-name v3_0_myopic_[s]"); do ps -o comm= -p $p | grep -q python && echo $p; done | tr '\n' ',' | sed 's/,$//')
for i in $(seq 40); do ps -o pid=,rss= -p $pids; sleep 3; done | awk '{if($2>m[$1])m[$1]=$2} END{for(p in m) printf "rss_max pid %s: %d MB\n", p, m[p]/1024}'
sysctl vm.swapusage
du -sk ~/personal_projects/balatro_rl/jobs/v3a
for K in 1 2 3; do d=$(echo runs/*/v3_0_myopic_s$K); echo "s$K: $(du -sk $d | cut -f1) KB; ckpt: $(ls $d/ckpt 2>/dev/null | tr '\n' ' ')"; du -sk $d/* $d/ckpt/* 2>/dev/null | sort -rn | head -6; done
