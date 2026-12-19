#!/bin/bash
# Guard for the No-AO baseline copies (A2's guard_v3a2.sh with the No-AO names and its own deadline); exits when no copy
# is left. Usage: guard_v3noao.sh YYYY-MM-DD, the SGT date the night starts on (the supervisor passes its own).
# The deadline, every loop, independent of the supervisor (launchd keeps the copies' process groups when the
# supervisor is gone): from the night's backstop (07:50) SIGTERM to each copy's process group, from 5 minutes later
# SIGKILL to any that survived. This is the normal end of night 1, so it writes no logs/guard.STOPPED.
# Every 30 s: 5 s peak RSS > 8 GB (rss_samples.tsv), battery < 20% on battery power.
# Every 5 min (hb.sh line -> logs/heartbeats.tsv): point RSS > 6.5 GB at 2 heartbeats in a row, swap growing across
# 3 heartbeats, memory_pressure free < 15%, jobs/v3noao > DISK_KB_MAX, ref_overflow_total or subsampled_total != 0,
# a nan or inf metric value in the last 2,000 lines of a running copy's newest log written since this guard started
# (explained_variance exempt: SB3 prints nan when the returns have zero variance; v3_noao_s1 post-mortem). A finished
# or dead copy's old log is never read, so an earlier night's NaN log cannot stop tonight's copies.
# On a rule: logs/guard.STOPPED first (sticky: the supervisor launches nothing more, this guard refuses to start again,
# and install_night.sh refuses the next night until a human has read logs/guard.log and moved the file aside), then
# kill -TERM each copy's process group (the newest checkpoint and its .resume.pkl stay), and SIGKILL to any group still
# alive 60 s later. The dry run (DRY set) checks the deadline only: the rules read the real machine.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
night_times "$1" || { echo "usage: $0 YYYY-MM-DD"; exit 1; }
cd "$J/run"
[ -f logs/guard.STOPPED ] && exit 0
st=logs/guard.status; echo "running $(date -u +%FT%TZ) night $1" > $st
me=$(ps -o pgid= -p $$ | tr -d ' ')   # never signal our own group (the supervisor's), even mid-launch
pgids() { for p in $(pgrep -f "$COPY"); do ps -o pgid= -p $p; done | tr -d ' ' | sort -u | grep -vx "$me"; }
stop() { echo "STOPPED $(date -u +%FT%TZ): $1" > logs/guard.STOPPED; echo "STOPPED $(date -u +%FT%TZ): $1" > $st
         echo "STOP $(date -u +%FT%TZ): $1" >> logs/guard.log; for g in $(pgids); do kill -TERM -- -$g; done
         for _ in $(seq 12); do [ -z "$(pgids)" ] && break; sleep 5; done
         for g in $(pgids); do echo "STOP $(date -u +%FT%TZ): SIGKILL pgid $g, alive 60 s after SIGTERM" >> logs/guard.log; kill -KILL -- -$g; done
         exit 0; }
termed=""
deadline() {
  [ "$(now)" -ge $backstop ] || return 0
  [ -z "$termed" ] && { termed=1; echo "BACKSTOP $(date -u -r "$(now)" +%FT%TZ): SIGTERM pgids $(pgids | tr '\n' ' ')" >> logs/guard.log
                        for g in $(pgids); do kill -TERM -- -$g; done; }
  if [ "$(now)" -ge $((backstop + 300)) ]; then
    for g in $(pgids); do echo "BACKSTOP $(date -u -r "$(now)" +%FT%TZ): SIGKILL pgid $g" >> logs/guard.log; kill -KILL -- -$g; done
  fi
}
# First non-finite SB3 table row ("|    loss    | nan    |") among the running copies' newest logs.
nonfinite() {
  for k in $SEEDS; do
    pgrep -f "run-name ${RUN}_s$k( |$)" >/dev/null || continue
    f=$(ls -t logs/${RUN}_s$k.*.log 2>/dev/null | head -1); [ -n "$f" ] && [ "$f" -nt "$st" ] || continue
    tail -n 2000 "$f" | grep -iE '^\|[[:space:]]+[A-Za-z0-9_./-]+[[:space:]]+\|[[:space:]]+[-+]?(nan|inf)[[:space:]]+\|' \
      | grep -v explained_variance | head -1 | tr -s ' ' | sed "s|^|s$k |"
  done | head -1
}
over=0; i=0; sw=()
rules() {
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
    dk=$(du -sk "$J" | cut -f1); [ $dk -gt $DISK_KB_MAX ] && stop "jobs/v3noao ${dk} KB > $DISK_KB_MAX KB"
    echo "$line" | grep -oE "s[123]:[0-9.]*,[0-9.]*," | grep -qE "[:,][0-9.]*[1-9]" && stop "nonzero ref_overflow/subsampled total: $line"
    nf=$(nonfinite); [ -n "$nf" ] && stop "non-finite training metric: $nf"
  fi
}
while :; do
  pgrep -f "$COPY" >/dev/null || { echo "DONE $(date -u +%FT%TZ)" > $st; exit 0; }
  deadline
  [ -z "$DRY" ] && rules
  i=$((i+1)); sleep ${GUARD_SLEEP:-30}
done
