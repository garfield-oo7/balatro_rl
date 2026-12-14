#!/bin/bash
# Dry run of supervisor_v3a2.sh with a fake trainer, evaluator and clock (no training, no evaluation, no launchd).
# Usage: dryrun.sh SCRATCH_DIR. Runs five scenarios and prints the supervisor log and the trainer calls of each.
set -u
here=$(cd "$(dirname "$0")" && pwd); base=$1
export SLEEP=1
at() { TZ=Asia/Singapore date -j -f "%Y-%m-%d %H:%M" "$1" +%s > "$FAKE_NOW"; }
wait_log() { for i in $(seq 60); do grep -q "$1" "$J/run/logs/supervisor.log" 2>/dev/null && return 0; sleep 0.5; done; echo "TIMEOUT waiting for: $1"; return 1; }
setup() {  # fresh scenario dir with modes for s1 s2 s3
  export DRY=$base/$1 J=$base/$1/job FAKE_NOW=$base/$1/now; rm -rf "$DRY"; mkdir -p "$J/run/logs"
  cp "$here/fake_train.sh" "$here/fake_eval.sh" "$DRY/"
  printf '%s\n' $2 | tr , '\n' > "$DRY/mode_v3_0_short_s1"; printf '%s\n' $3 | tr , '\n' > "$DRY/mode_v3_0_short_s2"
  printf '%s\n' $4 | tr , '\n' > "$DRY/mode_v3_0_short_s3"
}
show() { echo "--- $1: supervisor log"; sed 's/^[^ ]* //' "$J/run/logs/supervisor.log"; echo "--- calls"; cat "$DRY/calls.log" 2>/dev/null | cut -d' ' -f2-; echo; }

echo "=== 1. night 1: wait for 23:00; s2 crashes (never restarted); s3 dies once (resumed); s1 hangs past 07:40 (backstop)"
setup n1 hang crash die,run
at "2026-12-14 22:50"; bash "$here/supervisor_v3a2.sh" 2026-12-14 & sup=$!
sleep 3; at "2026-12-14 23:00"; wait_log "s3: resumed"; sleep 2
at "2026-12-15 07:35"; touch "$DRY/stop"; sleep 3
at "2026-12-15 07:50"; wait_log "exit"; wait $sup; show "night 1"

echo "=== 2. night 2 on night 1's folders: s2 still blocked by its Traceback; s1, s3 resume and finish; no evaluation"
mkdir -p "$base/n2"; rm -rf "$base/n2"/*; cp -R "$base/n1/." "$base/n2/"; export DRY=$base/n2 J=$base/n2/job FAKE_NOW=$base/n2/now
rm -f "$DRY/stop" "$DRY/calls.log"; : > "$J/run/logs/supervisor.log"
echo finish > "$DRY/mode_v3_0_short_s1"; echo finish > "$DRY/mode_v3_0_short_s3"
at "2026-12-15 23:00"; bash "$here/supervisor_v3a2.sh" 2026-12-15; show "night 2, one copy crashed"

echo "=== 3. night 2, all three finish: evaluation, then curves"
setup n3 finish finish finish
at "2026-12-15 23:00"; bash "$here/supervisor_v3a2.sh" 2026-12-15; show "all finish"

echo "=== 4. guard STOPPED: exit at once"
setup n4 run run run; echo "STOPPED earlier" > "$J/run/logs/guard.status"
at "2026-12-15 23:00"; bash "$here/supervisor_v3a2.sh" 2026-12-15; show "guard stopped"

echo "=== 5. wrong night, and a launch at 08:00 (outside the window)"
setup n5 run run run
at "2026-12-17 23:00"; bash "$here/supervisor_v3a2.sh" 2026-12-15
at "2026-12-15 08:00"; bash "$here/supervisor_v3a2.sh" 2026-12-15; show "wrong night"
pgrep -f "run-name v3_0_short_[s]" && echo "LEFTOVER COPIES" || echo "no copies left running"
