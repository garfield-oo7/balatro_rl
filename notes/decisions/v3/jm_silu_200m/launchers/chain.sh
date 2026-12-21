#!/bin/bash
# 3x200M jm_silu scaling chain (prereg: notes/decisions/v3/jm_silu_200m/prereg.md).
# Owner-approved window: through 2026-12-22 12:30 SGT (stop-at 12:15 SGT; start cutoff 09:30 SGT).
set -u
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_200m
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
START_CUTOFF=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H:%M:%S" "2026-12-22 09:30:00" +%s)
if [ "$(date +%s)" -ge "$START_CUTOFF" ]; then
  log "REFUSED: SGT $(TZ=Asia/Singapore date '+%F %H:%M') past 09:30 SGT cutoff; nothing started"
  exit 1
fi
state START
while IFS=$'\t' read -r idx B ARM SEEDS STEPS EXTRA; do
  [ -z "$B" ] && continue
  if [ -f "status/$B" ]; then log "SKIP $B (status: $(cat status/$B))"; continue; fi
  b=$(batt)
  echo "$b" | grep -q "AC Power" || { state "ABORT not on AC before $B: $b"; row "ABORT before batch $idx $B" "-" "not on AC power: chain aborted"; exit 1; }
  if [ "$(date +%s)" -ge "$START_CUTOFF" ]; then
    echo "not started: past 09:30 SGT" > "status/$B"
    state "CUTOFF $B"; row "C$idx batch $B not started" "-" "past 09:30 SGT start cutoff"
    break
  fi
  state "TRAIN $idx $B"
  row "L$idx launch batch $idx $B" "train_batch.sh $B ($EXTRA; seeds $SEEDS; $STEPS steps; schedule 200M)" "LAUNCHED (SGT $(TZ=Asia/Singapore date +%H:%M))"
  t0=$(date +%s)
  bash train_batch.sh "$B" < /dev/null; rc=$?
  mins=$(( ($(date +%s) - t0) / 60 ))
  if [ "$rc" -eq 0 ]; then
    state "EVAL $idx $B"
    bash eval_batch.sh "$B" < /dev/null; erc=$?
    echo "trained ${mins}m eval_rc=$erc" > "status/$B"
    row "E$idx batch $B finished + V3_DEV eval" "train_batch.sh $B; eval_batch.sh $B" "train ${mins} min; eval rc=$erc ($(grep "EVAL_DONE $B" run/logs/supervisor.log | tail -1 | cut -d' ' -f3-))"
  else
    why=$(cat "run/logs/$B/guard.STOPPED" 2>/dev/null || echo "no guard stop; rc=$rc")
    echo "failed ${mins}m: $why" > "status/$B"
    row "F$idx batch $B STOPPED/FAILED" "train_batch.sh $B" "after ${mins} min: $why"
  fi
done < batches.tsv
state DONE
