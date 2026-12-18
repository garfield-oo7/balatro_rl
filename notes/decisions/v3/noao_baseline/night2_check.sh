#!/bin/bash
# The check before night 2 (or any later resume night), run by day in the job copy: no training, no evaluation.
# install_night.sh night2 runs it and refuses the night on FAIL; the owner reads its output in the approval request.
# Usage: night2_check.sh. Exit 0 = PASS. Per copy:
# - a verified final.zip (sha256 = its artifacts.jsonl line): finished, nothing to resume;
# - otherwise its run folder must exist and hold a checkpoint whose zip and .resume.pkl both match artifacts.jsonl
#   (env.sh newest_bundle, the supervisor's own rule); the step and both sha256 are printed, and every newer cut save;
# - every log of the copy with a Traceback is listed; one in the copy's newest log FAILs (the supervisor would not
#   restart it).
# Also FAIL: logs/smoke.PASS does not name this job copy's head and module (night 2 runs no smoke), logs/guard.STOPPED
# exists, or a copy is running.
here=$(cd "$(dirname "$0")" && pwd); . "$here/env.sh"
cd "$J/run" || { echo "no job copy $J/run"; exit 1; }
fail=0; bad() { echo "FAIL $*"; fail=1; }
echo "night2 check $(TZ=Asia/Singapore date -r "$(now)" '+%F %H:%M SGT'), $J/run"
for K in $SEEDS; do
  d=$R/${RUN}_s$K
  if verified $d final.zip; then echo "ok   s$K: final.zip verified ($(sha $d/final.zip)); nothing to resume"; continue; fi
  [ -d $d ] || { bad "s$K: no run folder $d (night 2 never starts a copy fresh)"; continue; }
  out=$(newest_bundle $d)
  for z in $(echo "$out" | sed -n 's/^cut //p'); do echo "info s$K: checkpoint $z not verified against artifacts.jsonl (a cut save)"; done
  z=$(echo "$out" | sed -n 's/^ok //p')
  if [ -n "$z" ]; then
    echo "ok   s$K: resumes from step $z (zip $(sha $d/ckpt/ppo_${z}_steps.zip), resume.pkl $(sha $d/ckpt/ppo_${z}_steps.resume.pkl))"
  else
    bad "s$K: no checkpoint in $d whose zip and .resume.pkl match artifacts.jsonl (night 2 would not restart it)"
  fi
  newest=$(ls -t logs/${RUN}_s$K.*.log 2>/dev/null | head -1)
  for lg in $(ls -t logs/${RUN}_s$K.*.log 2>/dev/null); do
    c=$(grep -c Traceback $lg)
    [ "$c" = 0 ] && continue
    if [ $lg = "$newest" ]; then bad "s$K: Traceback in its newest log $lg (night 2 would not restart it)"
    else echo "info s$K: $c Traceback line(s) in older log $lg"; fi
  done
done
if [ -f logs/smoke.PASS ] && [ "$(head -1 logs/smoke.PASS)" = "$(ident)" ]; then echo "ok   smoke.PASS names this head and module ($(sed -n 2p logs/smoke.PASS))"
else bad "logs/smoke.PASS does not name this head and module ($(ident)); night 2 would launch nothing"; fi
[ -f logs/guard.STOPPED ] && bad "guard stopped the run: $(cat logs/guard.STOPPED)"
pgrep -f "$COPY" >/dev/null && bad "a copy is running"
echo "NIGHT2 CHECK $([ $fail = 0 ] && echo PASS || echo FAIL)"; exit $fail
