#!/bin/bash
# Dry run of supervisor_v3a2.sh with a fake trainer, evaluator, clock and power source (no training, no evaluation,
# no launchd, no guard). Copies are named dry_short_s1..3, so no real copy can match. Refuses while a real A2 copy or
# supervisor runs. Usage: dryrun.sh SCRATCH_DIR. Prints each scenario's supervisor log and trainer calls, then CHECK
# lines; exits 1 if any CHECK fails.
set -u
here=$(cd "$(dirname "$0")" && pwd); base=$1; fails=0
pgrep -f "run-name v3_0_short_s[123]( |$)|supervisor_v3a2[.]sh 20" >/dev/null && { echo "a real A2 copy or supervisor runs: no dry run"; exit 1; }
export SLEEP=1 RUN=dry_short
at() { TZ=Asia/Singapore date -j -f "%Y-%m-%d %H:%M" "$1" +%s > "$FAKE_NOW"; }
wait_log() { for i in $(seq 60); do grep -q "$1" "$J/run/logs/supervisor.log" 2>/dev/null && return 0; sleep 0.5; done; echo "TIMEOUT waiting for: $1"; fails=1; }
setup() {  # setup NAME MODES_S1 MODES_S2 MODES_S3 (comma-separated launch modes)
  export DRY=$base/$1 J=$base/$1/job FAKE_NOW=$base/$1/now; rm -rf "$DRY"; mkdir -p "$J/run/logs"
  cp "$here/fake_train.sh" "$here/fake_eval.sh" "$DRY/"
  echo $2 | tr , '\n' > "$DRY/mode_dry_short_s1"; echo $3 | tr , '\n' > "$DRY/mode_dry_short_s2"; echo $4 | tr , '\n' > "$DRY/mode_dry_short_s3"
}
sup() { bash "$here/supervisor_v3a2.sh" "$@"; }
show() { echo "--- $1: supervisor log"; sed 's/^[^ ]* //' "$J/run/logs/supervisor.log"; echo "--- calls"; cut -d' ' -f2- "$DRY/calls.log" 2>/dev/null; echo; }
check() { if grep -q "$2" "$J/run/logs/supervisor.log"; then echo "CHECK ok: $1"; else echo "CHECK FAIL: $1 (no '$2')"; fails=1; fi; }
calls() { local c; c=$(cat "$DRY/calls.log" 2>/dev/null | grep -c "$2"); [ "$c" = "$3" ] && echo "CHECK ok: $1" || { echo "CHECK FAIL: $1 ($c calls, want $3)"; fails=1; }; }

echo "=== 1. night 1: waits for 23:00; s2 crashes (never restarted); s3 dies once (resumed); s1 hangs past 07:40 (backstop)"
setup n1 hang crash die,run
at "2026-12-14 22:50"; sup 2026-12-14 & p=$!
sleep 3; at "2026-12-14 23:00"; wait_log "s3: resumed"; sleep 2
at "2026-12-15 07:35"; touch "$DRY/stop"; sleep 3
at "2026-12-15 07:50"; sleep 3; at "2026-12-15 07:56"; wait_log "exit"; wait $p; show "night 1"
calls "no launch before 23:00" "^[0-9]* dry_short_s1 fresh" 1
check "crashed copy not restarted" "s2: Traceback"; check "backstop SIGTERM" "backstop: SIGTERM"; check "no evaluation" "exit without evaluation"

echo "=== 2. night 2 on night 1's folders: s2 still blocked by its Traceback; s1, s3 resume and finish; no evaluation"
rm -rf "$base/n2"; cp -R "$base/n1" "$base/n2"; export DRY=$base/n2 J=$base/n2/job FAKE_NOW=$base/n2/now
rm -f "$DRY/stop" "$DRY/calls.log"; : > "$J/run/logs/supervisor.log"
echo finish > "$DRY/mode_dry_short_s1"; echo finish > "$DRY/mode_dry_short_s3"
at "2026-12-15 08:30"; sup 2026-12-14; check "yesterday's night refused" "not the night of 2026-12-14"
at "2026-12-15 23:00"; sup 2026-12-15; show "night 2, one copy crashed"
check "s2 still blocked" "s2: Traceback"; check "stops without evaluation" "no copy left to launch (2 of 3 final)"

echo "=== 3. night 2, all three finish: evaluation, then curves"
setup n3 finish finish finish
at "2026-12-15 23:00"; sup 2026-12-15; show "all finish"
calls "evaluation and 6 curve points" " eval " 7; check "done" "supervisor done"

echo "=== 4. evaluation fails: no curves"
setup n4 finish finish finish; touch "$DRY/evalfail"
at "2026-12-15 23:00"; sup 2026-12-15; show "evaluation fails"
calls "evaluation only" " eval " 1; check "incomplete status" "EVALUATION INCOMPLETE"

echo "=== 5. the guard stops the run while s2 would be resumed: nothing more is launched, the copies are stopped"
setup n5 run stopguard,run run
at "2026-12-15 23:00"; sup 2026-12-15; show "guard stop"
calls "s2 not relaunched" "dry_short_s2" 1; check "copies stopped" "guard STOPPED: SIGTERM"
pgrep -f "run-name dry_short_s[123]( |$)" >/dev/null && { echo "CHECK FAIL: copies left after the guard stop"; fails=1; } || echo "CHECK ok: no copy left after the guard stop"

echo "=== 6. a cut save falls back to the older checkpoint; a copy that died before its first checkpoint starts fresh"
setup n6 partial,finish early,finish finish
at "2026-12-15 23:00"; sup 2026-12-15; show "fallbacks"
check "cut save skipped" "checkpoint 99999999 not verified"; check "older checkpoint used" "s1: resumed from step 49152"
check "dead folder moved" "s2: no verified checkpoint; run folder moved"; check "evaluation after recovery" "supervisor done"

echo "=== 7. on battery at 23:00: waits; launches when AC returns"
setup n7 finish finish finish; touch "$DRY/battery"
at "2026-12-15 23:00"; sup 2026-12-15 & p=$!; wait_log "on battery"; sleep 2
calls "nothing on battery" "fresh" 0; rm "$DRY/battery"; wait $p; show "battery"
check "launched on AC" "supervisor done"

echo "=== 8. wrong night, and a supervisor that slept through its night"
setup n8 run run run
at "2026-12-17 23:00"; sup 2026-12-15; at "2026-12-15 07:59"; sup 2026-12-15; show "wrong night"
calls "nothing launched" "fresh" 0
echo "=== 9. an owner-approved early start (17:30) runs to the end in one go"
setup n9 finish finish finish
at "2026-12-14 17:20"; sup 2026-12-14 1730 & p=$!; sleep 3; calls "nothing before 17:30" "fresh" 0
at "2026-12-14 17:30"; wait $p; show "early start"
calls "three fresh starts" "fresh" 3; check "done" "curves complete"

pgrep -f "run-name dry_short_s[123]( |$)" >/dev/null && { echo "LEFTOVER COPIES"; fails=1; } || echo "no copies left running"
echo "DRYRUN $([ $fails = 0 ] && echo PASS || echo FAIL)"; exit $fails
