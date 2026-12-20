#!/bin/bash
# Owner-approved night of 20 Dec 2026 (approval ~23:25 SGT): Run A (NA + exact tanh) -> V3_DEV eval ->
# gate -> Run B (NA + B1+B2 fast tanh) -> V3_DEV eval. Launched by launchd (balatro.v3noao100m_na.chain).
# Gate before each launch: on AC power, inside 23:00-08:00 SGT with >= 60 min left; before B also: A's three copies
# exited 0 and no guard.STOPPED. Status lines go to chain.log; STATE holds the current stage.
set -u
D=/Users/garfield007/personal_projects/balatro_rl/jobs/v3noao100m_na
cd "$D" || exit 1
log() { echo "$(date -u +%FT%TZ) $*" | tee -a chain.log; }
state() { echo "$*" > STATE; log "STATE $*"; }
gate() {  # $1 = label
  local b h m mins
  b=$(pmset -g batt | head -1)
  echo "$b" | grep -q "AC Power" || { state "ABORT_$1 not on AC: $b"; exit 1; }
  h=$(TZ=Asia/Singapore date +%H); m=$(TZ=Asia/Singapore date +%M); mins=$((10#$h * 60 + 10#$m))
  # minutes until 08:00 SGT; window is 23:00-08:00
  if [ "$mins" -ge 1380 ]; then left=$((1440 - mins + 480)); elif [ "$mins" -lt 480 ]; then left=$((480 - mins)); else left=0; fi
  [ "$left" -ge 60 ] || { state "ABORT_$1 outside window or under 60 min left (SGT $h:$m)"; exit 1; }
  log "GATE_$1 ok: $b; SGT $h:$m, $left min of window left"
}
gate A
state TRAIN_A
bash train_arm.sh exact || { state "STOP_A train failed or guard stopped"; exit 1; }
state EVAL_A
bash eval_arm.sh exact || { state "STOP_A eval/check failed"; exit 1; }
[ -f ../v3noao100m_na_exact/run/logs/guard.STOPPED ] && { state "STOP_A guard.STOPPED present"; exit 1; }
gate B
state TRAIN_B
bash train_arm.sh b1b2 || { state "STOP_B train failed or guard stopped"; exit 1; }
state EVAL_B
bash eval_arm.sh b1b2 || { state "STOP_B eval/check failed"; exit 1; }
state DONE
