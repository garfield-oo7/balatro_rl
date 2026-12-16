#!/bin/bash
# Dry run of supervisor_v31t.sh with a fake trainer, evaluator, gate, clock and power source (no training, no
# evaluation, no launchd, no guard). Two scenarios (owner, 16 Dec): the normal path (arm L finishes, arm S starts by
# itself, a gate report for each arm) and the sticky guard stop. Copies are named dry_v31[LS]_s1..3, so no real copy
# can match. Refuses while a real copy or supervisor runs.
# Usage: dryrun.sh SCRATCH_DIR. Prints each scenario's supervisor log and trainer calls, then CHECK lines; exits 1 if
# any CHECK fails.
set -u
here=$(cd "$(dirname "$0")" && pwd); base=$1; fails=0
pgrep -f "run-name v3_1[LS]_s[123]( |$)|supervisor_v31t[.]sh 20" >/dev/null && { echo "a real copy or supervisor runs: no dry run"; exit 1; }
export SLEEP=1 BASE=dry_v31
at() { TZ=Asia/Singapore date -j -f "%Y-%m-%d %H:%M" "$1" +%s > "$FAKE_NOW"; }
setup() {  # setup NAME MODE [L_S3_MODE] (each copy's launch modes, comma-separated; arm L's s3 may differ)
  export DRY=$base/$1 J=$base/$1/job FAKE_NOW=$base/$1/now; rm -rf "$DRY"; mkdir -p "$J/run/logs"
  cp "$here/fake_train.sh" "$here/fake_eval.sh" "$DRY/"
  for a in L S; do for k in 1 2 3; do echo $2 | tr , '\n' > "$DRY/mode_dry_v31${a}_s$k"; done; done
  [ -n "${3:-}" ] && echo $3 | tr , '\n' > "$DRY/mode_dry_v31L_s3"
}
sup() { bash "$here/supervisor_v31t.sh" "$@"; }
show() { echo "--- $1: supervisor log"; sed 's/^[^ ]* //' "$J/run/logs/supervisor.log"; echo "--- calls"; cut -d' ' -f2- "$DRY/calls.log" 2>/dev/null; echo; }
check() { if grep -q "$2" "$J/run/logs/supervisor.log"; then echo "CHECK ok: $1"; else echo "CHECK FAIL: $1 (no '$2')"; fails=1; fi; }
calls() { local c; c=$(cat "$DRY/calls.log" 2>/dev/null | grep -c "$2"); [ "$c" = "$3" ] && echo "CHECK ok: $1" || { echo "CHECK FAIL: $1 ($c calls, want $3)"; fails=1; }; }
order() { local a b; a=$(grep -n "$2" "$J/run/logs/supervisor.log" | head -1 | cut -d: -f1); b=$(grep -n "$3" "$J/run/logs/supervisor.log" | head -1 | cut -d: -f1)
          [ -n "$a" ] && [ -n "$b" ] && [ "$a" -lt "$b" ] && echo "CHECK ok: $1" || { echo "CHECK FAIL: $1"; fails=1; }; }

echo "=== 1. normal path: arm L's three copies finish; its evaluation and gate; arm S starts by itself, finishes, gate"
setup n1 finish
at "2026-12-16 18:10"; sup 2026-12-16; show "normal path"
calls "three fresh L starts" "dry_v31L_s[123] fresh" 3; calls "three fresh S starts" "dry_v31S_s[123] fresh" 3
calls "two evaluations" " eval " 2
grep -q -- "--out eval/dry_v31L_5M_dev200" "$DRY/calls.log" && grep -q -- "--n 200" "$DRY/calls.log" && echo "CHECK ok: L evaluated on 200 deals" || { echo "CHECK FAIL: L evaluation args"; fails=1; }
check "arm L gate" "arm L gate written: GATE 5M dry"; check "arm S gate" "arm S gate written: GATE 5M dry"
order "S starts only after arm L done" "arm L done" "dry_v31S_s1: launch"
check "end" "arm S done"; check "done" "supervisor done"
grep -h -- "--timesteps" "$DRY"/calls.log >/dev/null; [ -f "$J/run/logs/gate_5m_dry_v31L.txt" ] && [ -f "$J/run/logs/gate_5m_dry_v31S.txt" ] && echo "CHECK ok: both gate files" || { echo "CHECK FAIL: gate files"; fails=1; }

echo "=== 2. guard stop during arm L (s3 trips it after all three launched): copies stopped, nothing relaunched, no evaluation, arm S never starts; a rerun refuses"
setup n2 run stopguard,run
at "2026-12-16 18:10"; sup 2026-12-16; show "guard stop"
check "copies stopped" "guard STOPPED: SIGTERM"; calls "no relaunch after the stop" "dry_v31L_s" 3
calls "no evaluation" " eval " 0; calls "arm S never launched" "dry_v31S" 0
sup 2026-12-16; calls "a rerun while STOPPED exists launches nothing" "dry_v31" 3
[ $(grep -c "guard STOPPED" "$J/run/logs/supervisor.log") -ge 2 ] && echo "CHECK ok: rerun exits on the sticky file" || { echo "CHECK FAIL: rerun"; fails=1; }
pgrep -f "run-name dry_v31[LS]_s[123]( |$)" >/dev/null && { echo "CHECK FAIL: copies left after the guard stop"; fails=1; } || echo "CHECK ok: no copy left after the guard stop"

pgrep -f "run-name dry_v31[LS]_s[123]( |$)" >/dev/null && { echo "LEFTOVER COPIES"; fails=1; } || echo "no copies left running"
echo "DRYRUN $([ $fails = 0 ] && echo PASS || echo FAIL)"; exit $fails
