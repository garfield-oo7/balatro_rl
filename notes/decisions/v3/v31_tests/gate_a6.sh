#!/bin/bash
# Speed gate (../v31/gate_a6.sh for the current arm, logs/arm), 10 minutes after the arm's first launch: per copy the last logged values, the
# steps/s window series, NaN and Traceback counts; RSS max over 40 samples 3 s apart; swap; disk. PASS needs steps/s
# window >= 200 per copy and ref_overflow_total = subsampled_total = 0; RSS above 4 GB per copy is flagged. ETA is
# 5M steps at the slowest copy's window. Report only: the supervisor does not act on it.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
cd "$J/run"; RUN=$(cur_run); echo "arm run $RUN"
ok=PASS; slow=99999
for K in $SEEDS; do
  f=$(ls -t logs/${RUN}_s$K.*.log | head -1); echo "== s$K ($f)"
  for k in total_timesteps steps_per_second_window ref_overflow_total subsampled_total hand_ref_overflow_total dead_ends forced_exits approx_kl clip_fraction explained_variance entropy_loss ep_len_mean ep_rew_mean; do
    val=$(grep -E "^\|    $k +\|" $f | tail -1 | awk -F'|' '{gsub(/ /,"",$3); print $3}'); echo "  $k=$val"
    case $k in steps_per_second_window) awk -v x="${val:-0}" 'BEGIN{exit !(x>=200)}' || ok="FAIL s$K sps=$val"
                                    slow=$(awk -v x="${val:-0}" -v m=$slow 'BEGIN{print (x<m)?x:m}');;
               ref_overflow_total|subsampled_total) [ "${val:-x}" = 0 ] || ok="FAIL s$K $k=$val";; esac
  done
  echo "  window_sps_series: $(grep -E 'steps_per_second_window' $f | awk -F'|' '{gsub(/ /,"",$3); printf "%s ", $3}')"
  echo "  nan/inf lines: $(grep -cwE 'nan|NaN|inf' $f)  traceback: $(grep -c Traceback $f)"
done
sysctl vm.swapusage
pids=$(for p in $(pgrep -f "$COPY"); do ps -o comm= -p $p | grep -q python && echo $p; done | tr '\n' ',' | sed 's/,$//')
rss=$([ -n "$pids" ] && for i in $(seq 40); do ps -o pid=,rss= -p $pids; sleep 3; done | awk '{if($2>m[$1])m[$1]=$2} END{for(p in m) printf "rss_max pid %s: %d MB%s\n", p, m[p]/1024, (m[p]>4194304)?" ABOVE 4 GB":""}')
echo "$rss"; echo "$rss" | grep -q "ABOVE 4 GB" && ok="FAIL rss above 4 GB"
du -sk "$J"
echo "GATE S1 $ok; ETA for 5M at the slowest copy: $(awk -v x=$slow 'BEGIN{printf "%.1f h", (x>0)?5000000/x/3600:-1}')"
