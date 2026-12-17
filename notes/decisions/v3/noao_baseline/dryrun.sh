#!/bin/bash
# Dry run of supervisor_v3noao.sh, night2_check.sh and the guard's deadline with a fake trainer, evaluator, smoke,
# ao_check, panel gate, clock, power source and build identity (no training, no evaluation, no launchd, no guard rule).
# Copies are named dry_noao_s1..3, so no real copy can match. Refuses while a real No-AO copy or supervisor runs.
# Usage: dryrun.sh SCRATCH_DIR. Prints each scenario's supervisor log and calls, then CHECK lines; exits 1 if any CHECK
# fails. A2's scenarios (ablation_a2/dryrun.sh) with night 1 ending at the backstop (no stop time), the smoke, the
# ao_check and panel gates, and the night modes: night1 never evaluates and never resumes another night's folder,
# night2 never smokes and never starts a copy fresh.
set -u
here=$(cd "$(dirname "$0")" && pwd); base=$1; fails=0
pgrep -f "run-name v3_noao_s[123]( |$)|supervisor_v3noao[.]sh night" >/dev/null && { echo "a real No-AO copy or supervisor runs: no dry run"; exit 1; }
export SLEEP=1 RUN=dry_noao
at() { TZ=Asia/Singapore date -j -f "%Y-%m-%d %H:%M" "$1" +%s > "$FAKE_NOW"; }
wait_log() { for i in $(seq 60); do grep -q "$1" "${2:-$J/run/logs/supervisor.log}" 2>/dev/null && return 0; sleep 0.5; done; echo "TIMEOUT waiting for: $1"; fails=1; }
setup() {  # setup NAME MODES_S1 MODES_S2 MODES_S3 (comma-separated launch modes)
  export DRY=$base/$1 J=$base/$1/job FAKE_NOW=$base/$1/now; rm -rf "$DRY"; mkdir -p "$J/run/logs"
  cp "$here"/fake_*.sh "$DRY/"; echo "head=dryhead module=drymodule" > "$DRY/ident"
  echo $2 | tr , '\n' > "$DRY/mode_dry_noao_s1"; echo $3 | tr , '\n' > "$DRY/mode_dry_noao_s2"; echo $4 | tr , '\n' > "$DRY/mode_dry_noao_s3"
}
bundle() {  # bundle K STEP...: copy K's run folder with a checkpoint (zip and .resume.pkl, both in the ledger) at each STEP
  local d=$J/run/runs/jackdaw_1.3.0/dry_noao_s$1 s f; shift; mkdir -p $d/ckpt
  for s in "$@"; do for f in ckpt/ppo_${s}_steps.zip ckpt/ppo_${s}_steps.resume.pkl; do
    echo $f$RANDOM > $d/$f; echo "{\"file\": \"$f\", \"run\": \"x\", \"sha256\": \"$(shasum -a 256 $d/$f | cut -d' ' -f1)\"}" >> $d/artifacts.jsonl
  done; done
}
smokepass() { { cat "$DRY/ident"; echo "dry_smoke earlier"; } > "$J/run/logs/smoke.PASS"; }
sup() { bash "$here/supervisor_v3noao.sh" "$@"; }
show() { echo "--- $1: supervisor log"; sed 's/^[^ ]* //' "$J/run/logs/supervisor.log"; echo "--- calls"; cut -d' ' -f2- "$DRY/calls.log" 2>/dev/null; echo; }
check() { if grep -q "$2" "$J/run/logs/supervisor.log"; then echo "CHECK ok: $1"; else echo "CHECK FAIL: $1 (no '$2')"; fails=1; fi; }
nocheck() { if grep -q "$2" "$J/run/logs/supervisor.log"; then echo "CHECK FAIL: $1 ('$2' logged)"; fails=1; else echo "CHECK ok: $1"; fi; }
calls() { local c; c=$(cat "$DRY/calls.log" 2>/dev/null | grep -c "$2"); [ "$c" = "$3" ] && echo "CHECK ok: $1" || { echo "CHECK FAIL: $1 ($c calls, want $3)"; fails=1; }; }
n2c() {  # n2c PASS|FAIL [PATTERN...]: night2_check.sh's verdict, and each PATTERN in its output
  local want=$1 o; shift; o=$(bash "$here/night2_check.sh" 2>&1); echo "--- night2_check"; echo "$o"
  echo "$o" | grep -q "NIGHT2 CHECK $want" && echo "CHECK ok: night2_check $want" || { echo "CHECK FAIL: night2_check not $want"; fails=1; }
  for p in "$@"; do echo "$o" | grep -q "$p" && echo "CHECK ok: night2_check says '$p'" || { echo "CHECK FAIL: night2_check lacks '$p'"; fails=1; }; done
}
finish_night1() {  # night 1 on $DRY's modes from 23:00 on 18 Dec, run to its end; then calls.log is cleared for night 2
  at "2026-12-18 23:00"; sup night1 2026-12-18
  check "night 1: three finals, no evaluation" "night1: all three final.zip verified; the evaluation waits"; calls "night 1 runs no evaluation" " eval " 0
  mv "$DRY/calls.log" "$DRY/calls.night1.log"; at "2026-12-19 23:00"
}

echo "=== 1. night 1: waits for 23:00; smoke first; s2 crashes (never restarted); s3 dies once (resumed); s1 and s3 train until the 07:50 backstop"
setup n1 run crash die,run
at "2026-12-18 22:50"; sup night1 2026-12-18 & p=$!
sleep 3; calls "no smoke before 23:00" " smoke" 0; at "2026-12-18 23:00"; wait_log "s3: resumed"; sleep 2
at "2026-12-19 07:35"; sleep 3
at "2026-12-19 07:50"; sleep 3; at "2026-12-19 07:56"; wait_log "exit"; wait $p; show "night 1"
calls "one smoke" " smoke" 1; calls "no launch before 23:00" "^[0-9]* dry_noao_s1 fresh" 1
check "smoke passed before any launch" "smoke PASS"
check "crashed copy not restarted" "s2: Traceback"; check "backstop SIGTERM" "backstop: SIGTERM"; check "no evaluation" "exit without evaluation"
calls "night 1 runs no evaluation" " eval " 0
[ "$(grep -n "smoke PASS" "$J/run/logs/supervisor.log" | cut -d: -f1)" -lt "$(grep -n "s1: launch 1" "$J/run/logs/supervisor.log" | cut -d: -f1)" ] && echo "CHECK ok: smoke before the first launch" || { echo "CHECK FAIL: a launch before the smoke"; fails=1; }

echo "=== 2. night 2 on night 1's folders: the day check FAILs on s2's Traceback; smoke not rerun; s2 still blocked; s1, s3 resume and finish; no evaluation"
rm -rf "$base/n2"; cp -R "$base/n1" "$base/n2"; export DRY=$base/n2 J=$base/n2/job FAKE_NOW=$base/n2/now
rm -f "$DRY/calls.log"; : > "$J/run/logs/supervisor.log"
echo finish > "$DRY/mode_dry_noao_s1"; echo finish > "$DRY/mode_dry_noao_s3"
at "2026-12-19 12:00"; n2c FAIL "s2: Traceback in its newest log" "ok   s1: resumes from step" "ok   s3: resumes from step" "ok   smoke.PASS"
at "2026-12-19 08:30"; sup night2 2026-12-18; check "yesterday's night refused" "not the night of 2026-12-18"
at "2026-12-19 23:00"; sup night2 2026-12-19; show "night 2, one copy crashed"
calls "smoke not rerun" " smoke" 0; check "PASS on record" "smoke: logs/smoke.PASS names this head and module"
check "s2 still blocked" "s2: Traceback"; check "stops without evaluation" "no copy left to launch (2 of 3 final)"
calls "s1 and s3 resumed, never fresh" "dry_noao_s[13] .*ppo_.*_steps.zip" 2; calls "no fresh start on night 2" "fresh" 0
echo "--- night 1 run again on these folders: refused"
at "2026-12-20 23:00"; : > "$J/run/logs/supervisor.log"; rm -f "$DRY/calls.log"; sup night1 2026-12-20
check "night1 refused on existing run folders" "so this is not night 1"; calls "nothing run" "fresh\| smoke" 0

echo "=== 3. all three finish on night 1 (no evaluation); night 2: the day check PASSes; evaluation, ao_check, panel gate, then curves each with ao_check"
setup n3 finish finish finish; finish_night1
n2c PASS "final.zip verified"
sup night2 2026-12-19; show "all finish"
calls "evaluation and 6 curve points" " eval " 7; calls "ao_check on the evaluation" " aocheck eval/dry_noao_30M_dev" 1
calls "ao_check on each curve point" " aocheck eval/curves/dry_noao_" 6; calls "panel gate once, on the evaluation" " panel eval/dry_noao_30M_dev" 1
calls "no training on night 2" "^[0-9]* dry_noao_s" 0
check "ao_check pass logged" "ao_check PASS"; check "panel valid logged" "panel valid"; check "done" "curves complete"

echo "=== 4. evaluation fails: no ao_check, no curves"
setup n4 finish finish finish; touch "$DRY/evalfail"; finish_night1
sup night2 2026-12-19; show "evaluation fails"
calls "evaluation only" " eval " 1; calls "no ao_check" " aocheck" 0; check "incomplete status" "EVALUATION INCOMPLETE"

echo "=== 5. ao_check fails: the evaluation is not a result, no panel gate, no curves"
setup n5 finish finish finish; touch "$DRY/aofail"; finish_night1
sup night2 2026-12-19; show "ao_check fails"
calls "evaluation only" " eval " 1; calls "no panel gate" " panel" 0; check "ao_check failure logged" "AO CHECK FAILED"

echo "=== 5b. the panel gate refuses: the evaluation is not a result, no curves"
setup n5b finish finish finish; touch "$DRY/panelfail"; finish_night1
sup night2 2026-12-19; show "panel invalid"
calls "evaluation only" " eval " 1; check "panel failure logged" "PANEL INVALID"; nocheck "no curves" "curves complete"

echo "=== 5c. a curve point's ao_check fails: that point is not a result, the others run, no 'curves complete'"
setup n5c finish finish finish; touch "$DRY/aofail_curves"; finish_night1
sup night2 2026-12-19; show "curve ao_check fails"
calls "evaluation and 6 curve points" " eval " 7; check "curve failure logged" "CURVE AO CHECK FAILED"; nocheck "curves not complete" "curves complete"

echo "=== 6. the guard stops the run while s2 would be resumed: nothing more is launched, the copies are stopped"
setup n6 run stopguard,run run
at "2026-12-19 23:00"; sup night1 2026-12-19; show "guard stop"
calls "s2 not relaunched" "dry_noao_s2" 1; check "copies stopped" "guard STOPPED: SIGTERM"
pgrep -f "run-name dry_noao_s[123]( |$)" >/dev/null && { echo "CHECK FAIL: copies left after the guard stop"; fails=1; } || echo "CHECK ok: no copy left after the guard stop"

echo "=== 7. night 1: a cut save falls back to the older checkpoint; a copy that died before its first checkpoint starts fresh"
setup n7 partial,finish early,finish finish
at "2026-12-19 23:00"; sup night1 2026-12-19; show "fallbacks"
check "cut save skipped" "checkpoint 99999999 not verified"; check "older checkpoint used" "s1: resumed from step 49152"
check "dead folder moved" "s2: no verified checkpoint; run folder moved"; check "three finals after recovery" "night1: all three final.zip verified"

echo "=== 8. on battery at 23:00: no smoke and no launch; both start when AC returns"
setup n8 finish finish finish; touch "$DRY/battery"
at "2026-12-19 23:00"; sup night1 2026-12-19 & p=$!; wait_log "on battery"; sleep 2
calls "no smoke on battery" " smoke" 0; calls "nothing launched on battery" "fresh" 0; rm "$DRY/battery"; wait $p; show "battery"
calls "smoke on AC" " smoke" 1; check "launched on AC" "night1: all three final.zip verified"

echo "=== 9. wrong night, a supervisor that slept through its night, and a bad mode"
setup n9 run run run
at "2026-12-21 23:00"; sup night1 2026-12-19; at "2026-12-19 07:59"; sup night1 2026-12-19; sup 2026-12-19; show "wrong night"
calls "nothing run" "fresh\| smoke" 0; check "no mode refused" "usage:"

echo "=== 10. an owner-approved early start (17:30) on night 1 runs the copies to their finals, no evaluation"
setup n10 finish finish finish
at "2026-12-18 17:20"; sup night1 2026-12-18 1730 & p=$!; sleep 3; calls "nothing before 17:30" "fresh\| smoke" 0
at "2026-12-18 17:30"; wait $p; show "early start"
calls "three fresh starts" "fresh" 3; check "three finals, no evaluation" "night1: all three final.zip verified"; calls "no evaluation" " eval " 0

echo "=== 11. the smoke fails: nothing is launched, the night ends"
setup n11 run run run; touch "$DRY/smokefail"
at "2026-12-18 23:00"; sup night1 2026-12-18; show "smoke fails"
calls "one smoke" " smoke" 1; calls "no copy launched" "fresh" 0; check "failure logged" "SMOKE FAILED"
[ -d "$J/run/runs" ] && { echo "CHECK FAIL: a run folder after a failed smoke"; fails=1; } || echo "CHECK ok: no run folder after a failed smoke"

echo "=== 12. night 1: a PASS for another head or module does not count: the smoke runs again"
setup n12 finish finish finish; { echo "head=oldhead module=drymodule"; echo "old_smoke"; } > "$J/run/logs/smoke.PASS"
at "2026-12-19 23:00"; sup night1 2026-12-19; show "stale PASS"
calls "smoke rerun" " smoke" 1; check "done" "night1: all three final.zip verified"

echo "=== 13. night 2 with a stale smoke PASS: the day check FAILs; no smoke, nothing launched, nothing trained from scratch"
setup n13 finish finish finish; bundle 1 49152; bundle 2 49152; bundle 3 49152
{ echo "head=oldhead module=drymodule"; echo "old_smoke"; } > "$J/run/logs/smoke.PASS"
at "2026-12-19 12:00"; n2c FAIL "smoke.PASS does not name this head and module"
at "2026-12-19 23:00"; sup night2 2026-12-19; show "night 2, stale smoke"
calls "no smoke" " smoke" 0; calls "no copy launched" "^[0-9]* dry_noao_s" 0; check "stale PASS logged" "night 2 runs no smoke: exit, nothing launched"

echo "=== 14. night 2: s2 has only a cut save, s3 has no run folder: the day check FAILs naming both; s1 resumes; s2 and s3 reported, not started"
setup n14 finish finish finish; bundle 1 49152; smokepass
d2=$J/run/runs/jackdaw_1.3.0/dry_noao_s2; mkdir -p $d2/ckpt; echo cut > $d2/ckpt/ppo_98304_steps.zip; echo cut > $d2/ckpt/ppo_98304_steps.resume.pkl
echo "night 1 log, no error" > "$J/run/logs/dry_noao_s2.1218_230500.n1.log"
at "2026-12-19 12:00"; n2c FAIL "s2: no checkpoint in" "s3: no run folder" "info s2: checkpoint 98304 not verified" "ok   s1: resumes from step 49152"
at "2026-12-19 23:00"; sup night2 2026-12-19; show "night 2, no bundle"
calls "s1 resumed" "dry_noao_s1 .*ppo_49152_steps.zip" 1; calls "s2 not launched" "^[0-9]* dry_noao_s2" 0; calls "s3 not launched" "^[0-9]* dry_noao_s3" 0
check "s2 reported" "s2: no verified checkpoint in .*not restarted (night 2 never starts a copy fresh): REPORT"
check "s3 reported" "s3: no run folder; not started (night 2 never starts a copy fresh): REPORT"
check "no evaluation" "no copy left to launch (1 of 3 final): exit without evaluation"
[ -d $d2 ] && ! ls -d ${d2}_dead_* >/dev/null 2>&1 && echo "CHECK ok: s2's folder kept as it was" || { echo "CHECK FAIL: s2's folder moved"; fails=1; }

echo "=== 15. the supervisor is lost on night 1: the guard's own deadline sends SIGTERM at 07:50 and SIGKILL to a survivor from 07:55"
setup n15 run stubborn run
at "2026-12-18 23:00"; sup night1 2026-12-18 & p=$!; wait_log "s3: launch 1"; sleep 1
kill -9 $(pgrep -f "supervisor_v3noao[.]sh night1 2026-12-18"); wait $p 2>/dev/null
pgrep -f "supervisor_v3noao[.]sh night1 2026-12-18" >/dev/null && { echo "CHECK FAIL: the supervisor survived kill -9"; fails=1; } || echo "CHECK ok: the supervisor is gone"
at "2026-12-19 07:49"; GUARD_SLEEP=1 bash "$here/guard_v3noao.sh" 2026-12-18 & g=$!; sleep 3
[ "$(pgrep -f "run-name dry_noao_s[123]( |$)" | wc -l | tr -d ' ')" -ge 3 ] && echo "CHECK ok: nothing stopped before 07:50" || { echo "CHECK FAIL: a copy stopped before 07:50"; fails=1; }
at "2026-12-19 07:50"; wait_log "BACKSTOP .*SIGTERM" "$J/run/logs/guard.log"; sleep 3
pgrep -f "run-name dry_noao_s[13]( |$)" >/dev/null && { echo "CHECK FAIL: s1 or s3 alive after SIGTERM"; fails=1; } || echo "CHECK ok: s1 and s3 stopped by SIGTERM"
pgrep -f "run-name dry_noao_s2( |$)" >/dev/null && echo "CHECK ok: s2 ignores SIGTERM" || { echo "CHECK FAIL: the stubborn copy died early"; fails=1; }
at "2026-12-19 07:56"; wait $g; echo "--- guard.log"; cat "$J/run/logs/guard.log"
grep -q "BACKSTOP .*SIGKILL" "$J/run/logs/guard.log" && echo "CHECK ok: SIGKILL from 07:55" || { echo "CHECK FAIL: no SIGKILL"; fails=1; }
pgrep -f "run-name dry_noao_s[123]( |$)" >/dev/null && { echo "CHECK FAIL: copies left after the guard's deadline"; fails=1; } || echo "CHECK ok: no copy left after the guard's deadline"
[ -f "$J/run/logs/guard.STOPPED" ] && { echo "CHECK FAIL: the deadline wrote guard.STOPPED"; fails=1; } || echo "CHECK ok: the deadline writes no guard.STOPPED"

echo "=== 16. night 2: the evaluation ignores SIGTERM at the backstop: SIGKILL from 07:55, not 5 s later"
setup n16 finish finish finish; finish_night1; touch "$DRY/evalhang"
sup night2 2026-12-19 & p=$!; wait_log "all three final.zip verified; V3_DEV evaluation"; sleep 2
at "2026-12-20 07:50"; wait_log "V3_DEV evaluation: SIGTERM at the backstop"; sleep 7
nocheck "no SIGKILL before 07:55" "SIGKILL 5 min after the backstop"
at "2026-12-20 07:56"; wait $p; show "evaluation hangs"
check "SIGKILL from 07:55" "V3_DEV evaluation: SIGKILL 5 min after the backstop"; check "incomplete" "EVALUATION INCOMPLETE"; calls "no ao_check" " aocheck" 0

echo "=== 17. night 2: the evaluation's leader exits 0 with a worker still in its group: SIGTERM, SIGKILL after 60 s, no ao_check"
setup n17 finish finish finish; finish_night1; touch "$DRY/evalorphan"
sup night2 2026-12-19 & p=$!; wait_log "leader exited with survivors"; sleep 7
o=$(cat "$DRY/orphan.pid"); kill -0 $o 2>/dev/null && echo "CHECK ok: the worker ignores SIGTERM" || { echo "CHECK FAIL: the worker died early"; fails=1; }
nocheck "no SIGKILL before 60 s" "survivors 60 s after the SIGTERM"
at "2026-12-19 23:02"; wait $p; show "orphaned worker"
check "SIGKILL after 60 s" "V3_DEV evaluation: survivors 60 s after the SIGTERM: SIGKILL"; check "not a pass" "V3_DEV evaluation: exit 1"
check "incomplete" "EVALUATION INCOMPLETE"; calls "no ao_check" " aocheck" 0
kill -0 $o 2>/dev/null && { echo "CHECK FAIL: the worker outlived the supervisor"; kill -9 $o; fails=1; } || echo "CHECK ok: no worker left"

pgrep -f "run-name dry_noao_s[123]( |$)" >/dev/null && { echo "LEFTOVER COPIES"; fails=1; } || echo "no copies left running"
echo "DRYRUN $([ $fails = 0 ] && echo PASS || echo FAIL)"; exit $fails
