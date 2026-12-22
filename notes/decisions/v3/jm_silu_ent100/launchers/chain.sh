#!/bin/bash
# Gated 3x200M -> 3x300M decoupled-entropy jm_silu chain (prereg: notes/decisions/v3/jm_silu_ent100/prereg.md).
# Owner approved immediate launch (22 Dec 12:35 SGT), subject to AC Power check before each batch.
# STRICT GATE: Batch 1 (jm_silu_300m_ent100) launches ONLY if Batch 0 gate_200m.py exits 0 (PASS).
set -u
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent100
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
PY="run/.venvs/py-j130-fast/bin/python"
state START
while IFS=$'\t' read -r idx B ARM SEEDS STEPS EXTRA; do
  [ -z "$B" ] && continue
  if [ -f "status/$B" ]; then log "SKIP $B (status: $(cat status/$B))"; continue; fi
  b=$(batt)
  echo "$b" | grep -q "AC Power" || { state "ABORT not on AC before $B: $b"; row "ABORT before batch $idx $B" "-" "not on AC power: chain aborted"; exit 1; }
  if [ "$B" = "jm_silu_300m_ent100" ] && [ ! -f "status/jm_silu_200m_ent100.PASS" ]; then
    echo "gated: Batch 0 did not PASS" > "status/$B"
    state "GATED_STOP $B"; row "G$idx batch $B skipped (200M gate)" "-" "jm_silu_200m_ent100 did not PASS; 300M run held"
    break
  fi
  state "TRAIN $idx $B"
  row "L$idx launch batch $idx $B" "train_batch.sh $B ($EXTRA; seeds $SEEDS; $STEPS steps)" "LAUNCHED (SGT $(TZ=Asia/Singapore date +%H:%M))"
  t0=$(date +%s)
  bash train_batch.sh "$B" < /dev/null; rc=$?
  mins=$(( ($(date +%s) - t0) / 60 ))
  if [ "$rc" -eq 0 ]; then
    state "EVAL $idx $B"
    bash eval_batch.sh "$B" < /dev/null; erc=$?
    echo "trained ${mins}m eval_rc=$erc" > "status/$B"
    row "E$idx batch $B finished + V3_DEV eval" "train_batch.sh $B; eval_batch.sh $B" "train ${mins} min; eval rc=$erc ($(grep "EVAL_DONE $B" run/logs/supervisor.log | tail -1 | cut -d' ' -f3-))"
    if [ "$B" = "jm_silu_200m_ent100" ]; then
      rm -f "status/jm_silu_200m_ent100.PASS"
      if [ "$erc" -eq 0 ]; then
        PYTHONPATH="$J/run/native/python" $PY "$J/gate_200m.py" "$J" "$J/gate_200m.json" > "run/logs/$B/gate_200m.txt" 2>&1; grc=$?
        row "G0 gate $B" "gate_200m.py" "gate rc=$grc: $(tail -1 run/logs/$B/gate_200m.txt)"
        if [ "$grc" -eq 0 ]; then
          echo "PASS $(date -u +%FT%TZ)" > "status/jm_silu_200m_ent100.PASS"
        else
          log "200M GATE DID NOT PASS (rc=$grc); stopping chain before 300M"
          break
        fi
      else
        log "Batch 0 eval failed (erc=$erc); stopping chain before 300M"
        break
      fi
    fi
  else
    why=$(cat "run/logs/$B/guard.STOPPED" 2>/dev/null || echo "no guard stop; rc=$rc")
    echo "failed ${mins}m: $why" > "status/$B"
    row "F$idx batch $B STOPPED/FAILED" "train_batch.sh $B" "after ${mins} min: $why"
    break
  fi
done < batches.tsv
state DONE
