#!/bin/bash
# Single-batch gated chain for v3_jm_silu_ent_move (Option A1 — Decoupled MoveJoker Entropy Tax).
# HELD FOR LATER LAUNCH — requires owner launch approval + AC Power before bootstrapping.
set -u
J=/Users/garfield007/personal_projects/balatro_rl/jobs/v3_jm_silu_ent_move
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

all_finals_present() {
  local run_prefix=$1 seeds=$2
  for K in $seeds; do [ -f "run/runs/jackdaw_1.3.0/${run_prefix}_s$K/final.zip" ] || return 1; done
  return 0
}

run_one_batch() {
  local idx=$1 B=$2
  local ROW ARM SEEDS STEPS EXTRA RUN first_s last_s eval_valid b t0 rc mins erc why
  ROW=$(awk -F'\t' -v b="$B" '$2==b' "$J/batches.tsv")
  [ -n "$ROW" ] || { log "ERROR unknown batch $B"; return 1; }
  ARM=$(echo "$ROW" | cut -f3); SEEDS=$(echo "$ROW" | cut -f4); STEPS=$(echo "$ROW" | cut -f5); EXTRA=$(echo "$ROW" | cut -f6)
  RUN="v3_entmv_$ARM"
  first_s=${SEEDS%% *}; last_s=${SEEDS##* }
  eval_valid="run/eval/${RUN}_s${first_s}-${last_s}_${B}_dev.VALID"

  if [ -f "status/$B" ]; then
    local st; st=$(cat "status/$B")
    if echo "$st" | grep -q "eval_rc=0" && [ -f "$eval_valid" ]; then
      log "SKIP $B (validated status: $st)"; return 0
    fi
    log "PREVIOUS STATUS FOR $B WAS NOT VALIDATED ($st); stopping safely"; return 1
  fi

  b=$(batt)
  echo "$b" | grep -q "AC Power" || {
    state "ABORT not on AC before $B: $b"
    row "ABORT before batch $idx $B" "-" "not on AC power: chain aborted"
    return 99
  }

  if [ -f "run/logs/$B/guard.STOPPED" ]; then
    why=$(cat "run/logs/$B/guard.STOPPED")
    log "REFUSING AUTO-RESUME $B: guard.STOPPED present ($why); requires explicit recovery amendment"
    state "STOPPED_BY_GUARD $idx $B: $why"
    return 1
  fi

  if all_finals_present "$RUN" "$SEEDS"; then
    log "RESUME_EVAL $B: all final.zip present with no guard stop; skipping training to preserve logs"
    rc=0; mins=0
  else
    local tmode="full"
    [ -d "run/runs/jackdaw_1.3.0/${RUN}_s${first_s}" ] && tmode="resume"
    state "TRAIN $idx $B ($tmode)"
    row "L$idx launch batch $idx $B ($tmode)" "train_batch.sh $B $tmode ($EXTRA; seeds $SEEDS; $STEPS steps)" "LAUNCHED (SGT $(TZ=Asia/Singapore date +%H:%M))"
    t0=$(date +%s)
    bash train_batch.sh "$B" "$tmode" < /dev/null; rc=$?
    mins=$(( ($(date +%s) - t0) / 60 ))
  fi

  if [ "$rc" -eq 0 ]; then
    state "EVAL $idx $B"
    bash eval_batch.sh "$B" < /dev/null; erc=$?
    echo "trained ${mins}m eval_rc=$erc" > "status/$B"
    row "E$idx batch $B finished + V3_DEV eval" "train_batch.sh $B; eval_batch.sh $B" "train ${mins} min; eval rc=$erc ($(grep "EVAL_DONE $B" run/logs/supervisor.log | tail -1 | cut -d' ' -f3-))"
    [ "$erc" -eq 0 ] && [ -f "$eval_valid" ] && return 0 || return 2
  else
    why=$(cat "run/logs/$B/guard.STOPPED" 2>/dev/null || echo "no guard stop; rc=$rc")
    echo "failed ${mins}m: $why" > "status/$B"
    row "F$idx batch $B STOPPED/FAILED" "train_batch.sh $B" "after ${mins} min: $why"
    return 1
  fi
}

state START
B0="jm_silu_200m_entmv015"
run_one_batch 0 "$B0"; rc0=$?
[ "$rc0" -eq 99 ] && exit 1
if [ "$rc0" -eq 0 ]; then
  mkdir -p "run/logs/$B0"
  rm -f "$J/gate_ent_move.json"
  PYTHONPATH="$J/run/native/python" $PY "$J/gate_ent_move.py" "$J" "$J/gate_ent_move.json" > "run/logs/$B0/gate_ent_move.txt" 2>&1; grc=$?
  json_verdict=""
  [ -f "$J/gate_ent_move.json" ] && json_verdict=$($PY -c 'import json,sys; print(json.load(open(sys.argv[1])).get("verdict",""))' "$J/gate_ent_move.json" 2>/dev/null || echo "")
  row "G0 gate $B0" "gate_ent_move.py" "gate rc=$grc json_verdict=${json_verdict:-MISSING}: $(tail -1 "run/logs/$B0/gate_ent_move.txt")"
  echo "${json_verdict:-FAIL}" > "status/gate_verdict"
fi
state DONE
