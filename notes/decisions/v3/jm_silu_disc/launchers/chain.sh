#!/bin/bash
# Gated canary -> 100M jm_silu chain (prereg: notes/decisions/v3/jm_silu_disc/prereg.md).
# Owner-approved window: now through 2026-12-22 12:30 SGT (stop-at 12:15 SGT; last 100M start 10:30 SGT).
# STRICT GATE: Batch 1 (jm_silu_100m) launches ONLY if Batch 0 canary_check.py returns exit code 0 (PASS).
set -u
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_disc
LOGTSV=$J/launch_log.tsv
cd "$J" || exit 1
mkdir -p status
log() { echo "$(date -u +%FT%TZ) $*" | tee -a chain.log; }
state() { echo "$*" > STATE; log "STATE $*"; }
batt() { pmset -g batt | tr '\t\n' '  ' | tr -s ' '; }
MODULE=$(shasum -a 256 run/native/python/balatro_native/_native.abi3.so | cut -c1-8)
row() {
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$1" "$(batt)" "$(git -C run rev-parse --short HEAD)" \
    "$MODULE (_native.abi3.so from wheel 7feed160, jackdaw 8eb474ef)" "$2" "$3" >> "$LOGTSV"
}
CANARY_CUTOFF=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H:%M:%S" "2026-12-22 11:45:00" +%s)
FULL_CUTOFF=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H:%M:%S" "2026-12-22 10:30:00" +%s)
PY="run/.venvs/py-j130-fast/bin/python"
if [ "$(date +%s)" -ge "$CANARY_CUTOFF" ]; then
  log "REFUSED: SGT $(TZ=Asia/Singapore date '+%F %H:%M') past 11:45 SGT cutoff; nothing started"
  exit 1
fi
state START
while IFS=$'\t' read -r idx B ARM SEEDS STEPS EXTRA; do
  [ -z "$B" ] && continue
  if [ -f "status/$B" ]; then log "SKIP $B (status: $(cat status/$B))"; continue; fi
  b=$(batt)
  echo "$b" | grep -q "AC Power" || { state "ABORT not on AC before $B: $b"; row "ABORT before batch $idx $B" "-" "not on AC power: chain aborted"; exit 1; }
  now=$(date +%s)
  case "$B" in
    canary_*)
      if [ "$now" -ge "$CANARY_CUTOFF" ]; then
        echo "not started: past 11:45 SGT" > "status/$B"
        state "CUTOFF $B"; row "C$idx batch $B not started" "-" "past 11:45 SGT cutoff"
        break
      fi ;;
    *)
      if [ ! -f "status/canary_jm_silu.PASS" ]; then
        echo "gated: canary did not PASS" > "status/$B"
        state "GATED_STOP $B"; row "G$idx batch $B skipped (canary gate)" "-" "canary_jm_silu did not PASS; 100M run held"
        break
      fi
      if [ "$now" -ge "$FULL_CUTOFF" ]; then
        echo "not started: past 10:30 SGT" > "status/$B"
        state "CUTOFF $B"; row "C$idx batch $B not started" "-" "past 10:30 SGT start cutoff"
        break
      fi ;;
  esac
  state "TRAIN $idx $B"
  row "L$idx launch batch $idx $B" "train_batch.sh $B ($EXTRA; seeds $SEEDS; $STEPS steps)" "LAUNCHED (SGT $(TZ=Asia/Singapore date +%H:%M))"
  t0=$(date +%s)
  bash train_batch.sh "$B" < /dev/null; rc=$?
  mins=$(( ($(date +%s) - t0) / 60 ))
  case "$B" in
    canary_*)
      why=$(cat "run/logs/$B/guard.STOPPED" 2>/dev/null || echo "no guard stop")
      rm -f "status/canary_jm_silu.PASS"
      PYTHONPATH="$J/run/native/python" $PY "$J/canary_check.py" "$J" "$J/canary_check.json" > "run/logs/$B/canary_check.txt" 2>&1; crc=$?
      echo "trained ${mins}m rc=$rc canary_check=$crc" > "status/$B"
      row "K$idx canary $B" "train_batch.sh $B; canary_check.py" "train ${mins} min rc=$rc ($why); canary_check rc=$crc: $(tail -1 run/logs/$B/canary_check.txt)"
      if [ "$rc" -eq 0 ] && [ "$crc" -eq 0 ]; then
        echo "PASS $(date -u +%FT%TZ)" > "status/canary_jm_silu.PASS"
      else
        log "CANARY GATE DID NOT PASS (train rc=$rc, canary_check rc=$crc); stopping chain before 100M"
        break
      fi ;;
    *)
      if [ "$rc" -eq 0 ]; then
        state "EVAL $idx $B"
        bash eval_batch.sh "$B" < /dev/null; erc=$?
        echo "trained ${mins}m eval_rc=$erc" > "status/$B"
        row "E$idx batch $B finished + V3_DEV eval" "train_batch.sh $B; eval_batch.sh $B" "train ${mins} min; eval rc=$erc ($(grep "EVAL_DONE $B" run/logs/supervisor.log | tail -1 | cut -d' ' -f3-))"
      else
        why=$(cat "run/logs/$B/guard.STOPPED" 2>/dev/null || echo "no guard stop; rc=$rc")
        echo "failed ${mins}m: $why" > "status/$B"
        row "F$idx batch $B STOPPED/FAILED" "train_batch.sh $B" "after ${mins} min: $why"
      fi ;;
  esac
done < batches.tsv
state DONE
