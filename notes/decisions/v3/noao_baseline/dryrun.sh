#!/bin/bash
# Dry run of supervisor_v3noao.sh with a fake trainer, evaluator, smoke, ao_check, clock, power source and build
# identity (no training, no evaluation, no launchd, no guard). Copies are named dry_noao_s1..3, so no real copy can
# match. Refuses while a real No-AO copy or supervisor runs. Usage: dryrun.sh SCRATCH_DIR. Prints each scenario's
# supervisor log and calls, then CHECK lines; exits 1 if any CHECK fails. A2's scenarios (ablation_a2/dryrun.sh) with
# night 1 ending at the backstop (no stop time), plus the smoke and the ao_check gate.
set -u
here=$(cd "$(dirname "$0")" && pwd); base=$1; fails=0
pgrep -f "run-name v3_noao_s[123]( |$)|supervisor_v3noao[.]sh 20" >/dev/null && { echo "a real No-AO copy or supervisor runs: no dry run"; exit 1; }
export SLEEP=1 RUN=dry_noao
at() { TZ=Asia/Singapore date -j -f "%Y-%m-%d %H:%M" "$1" +%s > "$FAKE_NOW"; }
wait_log() { for i in $(seq 60); do grep -q "$1" "$J/run/logs/supervisor.log" 2>/dev/null && return 0; sleep 0.5; done; echo "TIMEOUT waiting for: $1"; fails=1; }
setup() {  # setup NAME MODES_S1 MODES_S2 MODES_S3 (comma-separated launch modes)
  export DRY=$base/$1 J=$base/$1/job FAKE_NOW=$base/$1/now; rm -rf "$DRY"; mkdir -p "$J/run/logs"
  cp "$here"/fake_*.sh "$DRY/"; echo "head=dryhead module=drymodule" > "$DRY/ident"
  echo $2 | tr , '\n' > "$DRY/mode_dry_noao_s1"; echo $3 | tr , '\n' > "$DRY/mode_dry_noao_s2"; echo $4 | tr , '\n' > "$DRY/mode_dry_noao_s3"
}
sup() { bash "$here/supervisor_v3noao.sh" "$@"; }
show() { echo "--- $1: supervisor log"; sed 's/^[^ ]* //' "$J/run/logs/supervisor.log"; echo "--- calls"; cut -d' ' -f2- "$DRY/calls.log" 2>/dev/null; echo; }
check() { if grep -q "$2" "$J/run/logs/supervisor.log"; then echo "CHECK ok: $1"; else echo "CHECK FAIL: $1 (no '$2')"; fails=1; fi; }
calls() { local c; c=$(cat "$DRY/calls.log" 2>/dev/null | grep -c "$2"); [ "$c" = "$3" ] && echo "CHECK ok: $1" || { echo "CHECK FAIL: $1 ($c calls, want $3)"; fails=1; }; }

echo "=== 1. night 1: waits for 23:00; smoke first; s2 crashes (never restarted); s3 dies once (resumed); s1 and s3 train until the 07:50 backstop"
setup n1 run crash die,run
at "2026-12-18 22:50"; sup 2026-12-18 & p=$!
sleep 3; calls "no smoke before 23:00" " smoke" 0; at "2026-12-18 23:00"; wait_log "s3: resumed"; sleep 2
at "2026-12-19 07:35"; sleep 3
at "2026-12-19 07:50"; sleep 3; at "2026-12-19 07:56"; wait_log "exit"; wait $p; show "night 1"
calls "one smoke" " smoke" 1; calls "no launch before 23:00" "^[0-9]* dry_noao_s1 fresh" 1
check "smoke passed before any launch" "smoke PASS"
check "crashed copy not restarted" "s2: Traceback"; check "backstop SIGTERM" "backstop: SIGTERM"; check "no evaluation" "exit without evaluation"
[ "$(grep -n "smoke PASS" "$J/run/logs/supervisor.log" | cut -d: -f1)" -lt "$(grep -n "s1: launch 1" "$J/run/logs/supervisor.log" | cut -d: -f1)" ] && echo "CHECK ok: smoke before the first launch" || { echo "CHECK FAIL: a launch before the smoke"; fails=1; }

echo "=== 2. night 2 on night 1's folders: smoke not rerun; s2 still blocked by its Traceback; s1, s3 resume and finish; no evaluation"
rm -rf "$base/n2"; cp -R "$base/n1" "$base/n2"; export DRY=$base/n2 J=$base/n2/job FAKE_NOW=$base/n2/now
rm -f "$DRY/calls.log"; : > "$J/run/logs/supervisor.log"
echo finish > "$DRY/mode_dry_noao_s1"; echo finish > "$DRY/mode_dry_noao_s3"
at "2026-12-19 08:30"; sup 2026-12-18; check "yesterday's night refused" "not the night of 2026-12-18"
at "2026-12-19 23:00"; sup 2026-12-19; show "night 2, one copy crashed"
calls "smoke not rerun" " smoke" 0; check "PASS on record" "smoke: logs/smoke.PASS names this head and module"
check "s2 still blocked" "s2: Traceback"; check "stops without evaluation" "no copy left to launch (2 of 3 final)"

echo "=== 3. all three finish: smoke, evaluation, ao_check, then curves"
setup n3 finish finish finish
at "2026-12-19 23:00"; sup 2026-12-19; show "all finish"
calls "evaluation and 6 curve points" " eval " 7; calls "ao_check once, on the evaluation" " aocheck eval/dry_noao_30M_dev" 1
check "ao_check pass logged" "ao_check PASS"; check "done" "curves complete"

echo "=== 4. evaluation fails: no ao_check, no curves"
setup n4 finish finish finish; touch "$DRY/evalfail"
at "2026-12-19 23:00"; sup 2026-12-19; show "evaluation fails"
calls "evaluation only" " eval " 1; calls "no ao_check" " aocheck" 0; check "incomplete status" "EVALUATION INCOMPLETE"

echo "=== 5. ao_check fails: the evaluation is not a result, no curves"
setup n5 finish finish finish; touch "$DRY/aofail"
at "2026-12-19 23:00"; sup 2026-12-19; show "ao_check fails"
calls "evaluation only" " eval " 1; check "ao_check failure logged" "AO CHECK FAILED"

echo "=== 6. the guard stops the run while s2 would be resumed: nothing more is launched, the copies are stopped"
setup n6 run stopguard,run run
at "2026-12-19 23:00"; sup 2026-12-19; show "guard stop"
calls "s2 not relaunched" "dry_noao_s2" 1; check "copies stopped" "guard STOPPED: SIGTERM"
pgrep -f "run-name dry_noao_s[123]( |$)" >/dev/null && { echo "CHECK FAIL: copies left after the guard stop"; fails=1; } || echo "CHECK ok: no copy left after the guard stop"

echo "=== 7. a cut save falls back to the older checkpoint; a copy that died before its first checkpoint starts fresh"
setup n7 partial,finish early,finish finish
at "2026-12-19 23:00"; sup 2026-12-19; show "fallbacks"
check "cut save skipped" "checkpoint 99999999 not verified"; check "older checkpoint used" "s1: resumed from step 49152"
check "dead folder moved" "s2: no verified checkpoint; run folder moved"; check "evaluation after recovery" "supervisor done"

echo "=== 8. on battery at 23:00: no smoke and no launch; both start when AC returns"
setup n8 finish finish finish; touch "$DRY/battery"
at "2026-12-19 23:00"; sup 2026-12-19 & p=$!; wait_log "on battery"; sleep 2
calls "no smoke on battery" " smoke" 0; calls "nothing launched on battery" "fresh" 0; rm "$DRY/battery"; wait $p; show "battery"
calls "smoke on AC" " smoke" 1; check "launched on AC" "supervisor done"

echo "=== 9. wrong night, and a supervisor that slept through its night"
setup n9 run run run
at "2026-12-21 23:00"; sup 2026-12-19; at "2026-12-19 07:59"; sup 2026-12-19; show "wrong night"
calls "nothing run" "fresh\| smoke" 0

echo "=== 10. an owner-approved early start (17:30) runs to the end in one go"
setup n10 finish finish finish
at "2026-12-18 17:20"; sup 2026-12-18 1730 & p=$!; sleep 3; calls "nothing before 17:30" "fresh\| smoke" 0
at "2026-12-18 17:30"; wait $p; show "early start"
calls "three fresh starts" "fresh" 3; check "done" "curves complete"

echo "=== 11. the smoke fails: nothing is launched, the night ends"
setup n11 run run run; touch "$DRY/smokefail"
at "2026-12-18 23:00"; sup 2026-12-18; show "smoke fails"
calls "one smoke" " smoke" 1; calls "no copy launched" "fresh" 0; check "failure logged" "SMOKE FAILED"
[ -d "$J/run/runs" ] && { echo "CHECK FAIL: a run folder after a failed smoke"; fails=1; } || echo "CHECK ok: no run folder after a failed smoke"

echo "=== 12. a PASS for another head or module does not count: the smoke runs again"
setup n12 finish finish finish; { echo "head=oldhead module=drymodule"; echo "old_smoke"; } > "$J/run/logs/smoke.PASS"
at "2026-12-19 23:00"; sup 2026-12-19; show "stale PASS"
calls "smoke rerun" " smoke" 1; check "done" "supervisor done"

pgrep -f "run-name dry_noao_s[123]( |$)" >/dev/null && { echo "LEFTOVER COPIES"; fails=1; } || echo "no copies left running"
echo "DRYRUN $([ $fails = 0 ] && echo PASS || echo FAIL)"; exit $fails
