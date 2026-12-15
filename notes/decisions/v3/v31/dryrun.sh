#!/bin/bash
# Dry run of supervisor_v31.sh with a fake trainer, evaluator, clock and power source (no training, no evaluation,
# no launchd, no guard). A2's dryrun.sh with the continuous-run times (env.sh: opening now, OUTER_DAYS bound). Copies
# are named dry_v31_s1..3, so no real copy can match. Refuses while a real v3.1 copy or supervisor runs.
# Usage: dryrun.sh SCRATCH_DIR. Prints each scenario's supervisor log and trainer calls, then CHECK lines; exits 1 if
# any CHECK fails.
set -u
here=$(cd "$(dirname "$0")" && pwd); base=$1; fails=0
pgrep -f "run-name v3_1_s[123]( |$)|supervisor_v31[.]sh 20" >/dev/null && { echo "a real v3.1 copy or supervisor runs: no dry run"; exit 1; }
export SLEEP=1 RUN=dry_v31
at() { TZ=Asia/Singapore date -j -f "%Y-%m-%d %H:%M" "$1" +%s > "$FAKE_NOW"; }
wait_log() { for i in $(seq 60); do grep -q "$1" "$J/run/logs/supervisor.log" 2>/dev/null && return 0; sleep 0.5; done; echo "TIMEOUT waiting for: $1"; fails=1; }
setup() {  # setup NAME MODES_S1 MODES_S2 MODES_S3 (comma-separated launch modes)
  export DRY=$base/$1 J=$base/$1/job FAKE_NOW=$base/$1/now; rm -rf "$DRY"; mkdir -p "$J/run/logs"
  cp "$here/fake_train.sh" "$here/fake_eval.sh" "$DRY/"
  echo $2 | tr , '\n' > "$DRY/mode_dry_v31_s1"; echo $3 | tr , '\n' > "$DRY/mode_dry_v31_s2"; echo $4 | tr , '\n' > "$DRY/mode_dry_v31_s3"
}
sup() { bash "$here/supervisor_v31.sh" "$@"; }
show() { echo "--- $1: supervisor log"; sed 's/^[^ ]* //' "$J/run/logs/supervisor.log"; echo "--- calls"; cut -d' ' -f2- "$DRY/calls.log" 2>/dev/null; echo; }
check() { if grep -q "$2" "$J/run/logs/supervisor.log"; then echo "CHECK ok: $1"; else echo "CHECK FAIL: $1 (no '$2')"; fails=1; fi; }
calls() { local c; c=$(cat "$DRY/calls.log" 2>/dev/null | grep -c "$2"); [ "$c" = "$3" ] && echo "CHECK ok: $1" || { echo "CHECK FAIL: $1 ($c calls, want $3)"; fails=1; }; }

echo "=== 1. start now (no opening time): all three finish; evaluation, then 6 curve points; no stop-at anywhere"
setup n1 finish finish finish
at "2026-12-15 15:10"; sup 2026-12-15; show "all finish"
calls "three fresh starts" "fresh" 3; calls "evaluation and 6 curve points" " eval " 7; check "done" "curves complete"

echo "=== 2. s2 crashes (never restarted); s3 dies once (resumed); s1 finishes: no evaluation"
setup n2 finish crash die,finish
at "2026-12-15 15:10"; sup 2026-12-15; show "crash and resume"
check "crashed copy not restarted" "s2: Traceback"; check "died copy resumed" "s3: resumed"
check "stops without evaluation" "no copy left to launch (2 of 3 final)"

echo "=== 3. runs past the old 07:30 / 07:50 limits of the next morning without a backstop"
setup n3 run run run
at "2026-12-15 15:10"; sup 2026-12-15 & p=$!; wait_log "s3: launch"; sleep 2
at "2026-12-16 07:55"; sleep 3; at "2026-12-17 09:00"; sleep 3
grep -q "backstop" "$J/run/logs/supervisor.log" && { echo "CHECK FAIL: backstop before the outer bound"; fails=1; } || echo "CHECK ok: no backstop on the next mornings"
at "2026-12-22 15:31"; wait_log "backstop: SIGTERM"; sleep 3; at "2026-12-22 15:40"; wait $p; show "outer bound"
check "backstop at the outer bound" "backstop: SIGTERM"

echo "=== 4. evaluation fails: no curves"
setup n4 finish finish finish; touch "$DRY/evalfail"
at "2026-12-15 15:10"; sup 2026-12-15; show "evaluation fails"
calls "evaluation only" " eval " 1; check "incomplete status" "EVALUATION INCOMPLETE"

echo "=== 5. the guard stops the run while s2 would be resumed: nothing more is launched, the copies are stopped"
setup n5 run stopguard,run run
at "2026-12-15 15:10"; sup 2026-12-15; show "guard stop"
calls "s2 not relaunched" "dry_v31_s2" 1; check "copies stopped" "guard STOPPED: SIGTERM"
pgrep -f "run-name dry_v31_s[123]( |$)" >/dev/null && { echo "CHECK FAIL: copies left after the guard stop"; fails=1; } || echo "CHECK ok: no copy left after the guard stop"

echo "=== 6. a cut save falls back to the older checkpoint; a copy that died before its first checkpoint starts fresh"
setup n6 partial,finish early,finish finish
at "2026-12-15 15:10"; sup 2026-12-15; show "fallbacks"
check "cut save skipped" "checkpoint 99999999 not verified"; check "older checkpoint used" "s1: resumed from step 49152"
check "dead folder moved" "s2: no verified checkpoint; run folder moved"; check "evaluation after recovery" "supervisor done"

echo "=== 7. on battery: waits; launches when AC returns"
setup n7 finish finish finish; touch "$DRY/battery"
at "2026-12-15 15:10"; sup 2026-12-15 & p=$!; wait_log "on battery"; sleep 2
calls "nothing on battery" "fresh" 0; rm "$DRY/battery"; wait $p; show "battery"
check "launched on AC" "supervisor done"

echo "=== 8. a later date's supervisor refuses today; an explicit later opening time waits for it"
setup n8 finish finish finish
at "2026-12-15 15:10"; sup 2026-12-16; check "tomorrow refused" "outside the run's bounds"
sup 2026-12-15 1530 & p=$!; sleep 3; calls "nothing before 15:30" "fresh" 0
at "2026-12-15 15:30"; wait $p; show "later opening"
calls "three fresh starts" "fresh" 3; check "done" "curves complete"

pgrep -f "run-name dry_v31_s[123]( |$)" >/dev/null && { echo "LEFTOVER COPIES"; fails=1; } || echo "no copies left running"
echo "DRYRUN $([ $fails = 0 ] && echo PASS || echo FAIL)"; exit $fails
