#!/bin/bash
# Gate A6, 10 minutes after the first launch of a night: per copy the last logged values, the steps/s window series,
# NaN and Traceback counts; RSS max over 40 samples 3 s apart; swap; disk. PASS needs steps/s window >= 450 per copy
# and ref_overflow_total = subsampled_total = 0. TWO-NIGHT needs >= 500 steps/s per copy (30M over night 1's 23:00 to
# 07:50 less the smoke, about 520 min, and night 2's 510 min, less about 30 min of evaluation and curves); below it the
# run needs a third night. Report only: the supervisor does not act on it. (A2's gate, unchanged but for this comment.)
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
cd "$J/run"
ok=PASS; two=OK
for K in $SEEDS; do
  f=$(ls -t logs/${RUN}_s$K.*.log | head -1); echo "== s$K ($f)"
  for k in total_timesteps steps_per_second_window ref_overflow_total subsampled_total dead_ends forced_exits approx_kl clip_fraction explained_variance entropy_loss ep_len_mean ep_rew_mean; do
    val=$(grep -E "^\|    $k +\|" $f | tail -1 | awk -F'|' '{gsub(/ /,"",$3); print $3}'); echo "  $k=$val"
    case $k in steps_per_second_window) awk -v x="${val:-0}" 'BEGIN{exit !(x>=450)}' || ok="FAIL s$K sps=$val"
                                    awk -v x="${val:-0}" 'BEGIN{exit !(x>=500)}' || two="AT RISK s$K sps=$val";;
               ref_overflow_total|subsampled_total) [ "${val:-x}" = 0 ] || ok="FAIL s$K $k=$val";; esac
  done
  echo "  window_sps_series: $(grep -E 'steps_per_second_window' $f | awk -F'|' '{gsub(/ /,"",$3); printf "%s ", $3}')"
  echo "  nan/inf lines: $(grep -cwE 'nan|NaN|inf' $f)  traceback: $(grep -c Traceback $f)"
done
sysctl vm.swapusage
pids=$(for p in $(pgrep -f "$COPY"); do ps -o comm= -p $p | grep -q python && echo $p; done | tr '\n' ',' | sed 's/,$//')
[ -n "$pids" ] && for i in $(seq 40); do ps -o pid=,rss= -p $pids; sleep 3; done | awk '{if($2>m[$1])m[$1]=$2} END{for(p in m) printf "rss_max pid %s: %d MB\n", p, m[p]/1024}'
du -sk "$J"
echo "GATE A6 $ok; TWO-NIGHT $two"
