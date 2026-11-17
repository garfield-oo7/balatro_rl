#!/usr/bin/env bash
# Wake signal for one launch attempt of shop04 lane K (a copy of first_campaign/build/watch_lane.sh with logs/shop04;
# preregistration.md "End of a lane and the watcher"). Run on the
# Linux box in the background (run_in_background, so it wakes its thread when it exits):
#   bash notes/decisions/rust_port/shop04/build/watch_lane.sh K [ATTEMPT]
# ATTEMPT defaults to lane K's latest line in ~/jru/wt_launch/logs/shop04/launch.txt on the Mac. The watcher is
# bound to that attempt's output file and pid only, so an earlier attempt's LANE_EXIT never ends it. It prints one
# final line and exits:
#   LANE_EXIT <status> ...   the lane script returned (read the copies' outcome from lane_done / .fired / _stopped_)
#   GONE ...                 the attempt's pid is gone without a marker (wrapper killed, SIGKILL, crash, reboot)
#   SSH_FAIL ...             10 checks in a row could not reach the Mac
# Checks in between print nothing; one check every POLL seconds (default 60). WT and SSH can be overridden (tests).
set -u
K=${1:?lane K}; ATTEMPT=${2:-}
WT=${WT:-'~/jru/wt_launch'}; SSH=${SSH:-ssh -o ConnectTimeout=15 -o ServerAliveInterval=30 -o ServerAliveCountMax=4 mac}; POLL=${POLL:-60}
remote() { $SSH "cd $WT && $1"; }
line=$(remote "grep '^lane $K attempt ${ATTEMPT:-}' logs/shop04/launch.txt | tail -n 1") || { echo "SSH_FAIL reading launch.txt"; exit 1; }
[ -n "$line" ] || { echo "NO_ATTEMPT lane $K ${ATTEMPT:-latest} in launch.txt"; exit 1; }
set -- $line                                  # lane K attempt A pid P out F
ATTEMPT=$4; PID=$6; OUT=$8
echo "watching lane $K attempt $ATTEMPT pid $PID out $OUT" >&2
fails=0
while :; do
  r=$(remote "m=\$(grep -m1 '^LANE_EXIT' '$OUT' 2>/dev/null); if [ -n \"\$m\" ]; then echo \"\$m\"; elif kill -0 $PID 2>/dev/null; then echo RUNNING; else m=\$(grep -m1 '^LANE_EXIT' '$OUT' 2>/dev/null); echo \"\${m:-GONE}\"; fi")
  if [ -z "$r" ]; then
    fails=$((fails + 1)); [ "$fails" -lt 10 ] || { echo "SSH_FAIL lane $K attempt $ATTEMPT: 10 checks in a row"; exit 2; }
  else
    fails=0
    case $r in
      RUNNING) ;;
      LANE_EXIT*) echo "$r lane $K attempt $ATTEMPT"; exit 0 ;;
      *) echo "GONE lane $K attempt $ATTEMPT pid $PID: no LANE_EXIT in $OUT"; exit 3 ;;
    esac
  fi
  sleep "$POLL"
done
