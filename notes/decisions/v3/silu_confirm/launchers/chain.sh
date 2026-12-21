#!/bin/bash
# The SiLU confirmation night (prereg: notes/decisions/v3/silu_confirm/prereg.md). STAGED: loaded by launchd
# (balatro.v3silucf.chain) only after the owner approves the night. For each batch in batches.tsv, in order:
#   gate: on AC power (else ABORT); no batch starts at or after 08:45 SGT (it could not finish by the 09:50 stop);
#   canary: train_batch.sh (3 x 15M, 20-minute cap) -> canary_check.py; its result never stops the chain;
#   noao_*: train_batch.sh (3 x 100M) -> eval_batch.sh when all three finals exist.
# After the last batch: readout.py when all four confirmation panels exist. status/ markers let a relaunch skip
# finished batches. One row per event in launch_log.tsv (copied into the notes at close-out).
set -u
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_silu_confirm
LOGTSV=$J/launch_log.tsv
cd "$J" || exit 1
mkdir -p status
log() { echo "$(date -u +%FT%TZ) $*" | tee -a chain.log; }
state() { echo "$*" > STATE; log "STATE $*"; }
batt() { pmset -g batt | tr '\t\n' '  ' | tr -s ' '; }
MODULE=$(shasum -a 256 run/native/python/balatro_native/_native.abi3.so | cut -c1-8)
row() {  # step command result
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$1" "$(batt)" "$(git -C run rev-parse --short HEAD)" \
    "$MODULE (_native.abi3.so from wheel 7feed160, jackdaw 8eb474ef)" "$2" "$3" >> "$LOGTSV"
}
sgt_min() { local h m; h=$(TZ=Asia/Singapore date +%H); m=$(TZ=Asia/Singapore date +%M); echo $((10#$h * 60 + 10#$m)); }
since23() { local x; x=$(sgt_min); [ "$x" -ge 1380 ] && echo $((x - 1380)) || echo $((x + 60)); }   # minutes since 23:00 SGT
LAST_START=585   # 08:45 SGT (owner window through 10:00 SGT, stop-at 09:50 SGT)
PY="run/.venvs/py-j130-fast/bin/python"
# Refuse to start outside the window (before 23:00 or at/after 08:45 SGT) and write no status/ marker, so a load at the
# wrong time does not mark every batch "not started" and void the night.
if [ "$(since23)" -ge "$LAST_START" ]; then
  log "REFUSED: SGT $(TZ=Asia/Singapore date +%H:%M) is outside 23:00-08:45; nothing started, no markers written"
  exit 1
fi
state START
while IFS=$'\t' read -r idx B ARM SEEDS STEPS EXTRA; do
  [ -z "$B" ] && continue
  if [ -f "status/$B" ]; then log "SKIP $B (status: $(cat status/$B))"; continue; fi
  b=$(batt)
  echo "$b" | grep -q "AC Power" || { state "ABORT not on AC before $B: $b"; row "ABORT before batch $idx $B" "-" "not on AC power: chain aborted"; exit 1; }
  if [ "$(since23)" -ge "$LAST_START" ]; then
    echo "not started: SGT $(TZ=Asia/Singapore date +%H:%M) past 08:45" > "status/$B"
    state "CUTOFF $B"; row "C$idx batch $B not started" "-" "SGT $(TZ=Asia/Singapore date +%H:%M) >= 08:45 start cutoff"
    continue
  fi
  state "TRAIN $idx $B"
  row "L$idx launch batch $idx $B" "train_batch.sh $B ($EXTRA; seeds $SEEDS; $STEPS steps)" "LAUNCHED (SGT $(TZ=Asia/Singapore date +%H:%M))"
  t0=$(date +%s)
  bash train_batch.sh "$B" < /dev/null; rc=$?
  mins=$(( ($(date +%s) - t0) / 60 ))
  case "$B" in
    canary_*)
      why=$(cat "run/logs/$B/guard.STOPPED" 2>/dev/null || echo "no guard stop")
      PYTHONPATH="$J/run/native/python" $PY "$J/canary_check.py" "$J" "$J/canary_check.json" > "run/logs/$B/canary_check.txt" 2>&1; crc=$?
      echo "trained ${mins}m rc=$rc canary_check=$crc" > "status/$B"
      row "K$idx canary $B" "train_batch.sh $B; canary_check.py" "train ${mins} min rc=$rc ($why); canary_check rc=$crc: $(tail -1 run/logs/$B/canary_check.txt)" ;;
    *)
      if [ "$rc" -eq 0 ]; then
        state "EVAL $idx $B"
        bash eval_batch.sh "$B" < /dev/null; erc=$?
        echo "trained ${mins}m eval_rc=$erc" > "status/$B"
        row "E$idx batch $B finished + V3_DEV eval" "train_batch.sh $B; eval_batch.sh $B" "train ${mins} min; eval rc=$erc ($(grep "EVAL_DONE $B" run/logs/supervisor.log | tail -1 | cut -d' ' -f3-))"
      else
        why=$(cat "run/logs/$B/guard.STOPPED" 2>/dev/null || echo "no guard stop; rc=$rc")
        echo "failed ${mins}m: $why" > "status/$B"
        row "F$idx batch $B FAILED (chain advances)" "train_batch.sh $B" "after ${mins} min: $why"
      fi ;;
  esac
done < batches.tsv
WANT_PANELS=$(awk -F'\t' '$2 ~ /^noao_/' batches.tsv | wc -l | tr -d ' ')
if [ "$(ls run/eval/v3_silucf_noao_*_100M_dev.VALID 2>/dev/null | wc -l | tr -d ' ')" -eq "$WANT_PANELS" ]; then
  PYTHONPATH="$J/run/native/python" $PY "$J/readout.py" "$J/readout.json" > "$J/readout.txt" 2>&1
  row "R readout" "readout.py" "rc=$?: $(tail -1 $J/readout.txt)"
fi
state DONE
